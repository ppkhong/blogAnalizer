import http.cookiejar
import json
import sys
import tempfile
import threading
import unittest
from functools import partial
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener
from http.server import ThreadingHTTPServer


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auth_server


class AuthServerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.users_file = Path(self.temp_dir.name) / "users.properties"
        auth_server.save_user(
            self.users_file,
            "owner@example.com",
            auth_server.password_hash("correct horse battery staple"),
        )
        handler = partial(auth_server.DashboardHandler, users_file=self.users_file)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        host, port = self.server.server_address
        self.base_url = f"http://{host}:{port}"
        self.opener = build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=2)
        self.temp_dir.cleanup()

    def request(self, path, data=None, headers=None):
        request = Request(self.base_url + path, data=data, headers=headers or {})
        return self.opener.open(request, timeout=5)

    def test_password_is_hashed_and_only_authenticated_session_reads_data(self):
        stored = self.users_file.read_text(encoding="utf-8")
        self.assertNotIn("correct horse battery staple", stored)
        self.assertEqual(self.users_file.stat().st_mode & 0o777, 0o600)

        with self.assertRaises(HTTPError) as invalid_login:
            self.request(
                "/auth/login",
                data=json.dumps(
                    {"email": "owner@example.com", "password": "wrong password"}
                ).encode(),
                headers={"Content-Type": "application/json"},
            )
        self.assertEqual(invalid_login.exception.code, 401)

        with self.assertRaises(HTTPError) as anonymous_data:
            self.request("/data/posts.json", headers={"Accept": "application/json"})
        self.assertEqual(anonymous_data.exception.code, 401)

        login = self.request(
            "/auth/login",
            data=json.dumps(
                {"email": "OWNER@example.com", "password": "correct horse battery staple"}
            ).encode(),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(login.status, 200)
        self.assertIn("HttpOnly", login.headers["Set-Cookie"])

        data = self.request("/data/posts.json")
        payload = json.load(data)
        self.assertGreater(len(payload["posts"]), 0)

        self.request("/auth/logout", data=b"", headers={"Content-Length": "0"})
        with self.assertRaises(HTTPError) as logged_out_data:
            self.request("/data/posts.json", headers={"Accept": "application/json"})
        self.assertEqual(logged_out_data.exception.code, 401)

    def test_login_page_is_public_but_account_file_and_python_sources_are_not_served(self):
        self.assertEqual(urlsplit(self.request("/login.html").url).path, "/login.html")
        for path in ("/users.properties", "/%75sers.properties", "/auth_server.py"):
            with self.assertRaises(HTTPError) as response:
                self.request(path)
            self.assertEqual(response.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
