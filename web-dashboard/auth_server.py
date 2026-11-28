#!/usr/bin/env python3
"""Local dashboard server with password-hash authentication."""

import argparse
import base64
import getpass
import hashlib
import hmac
import json
import os
import secrets
import tempfile
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit


WEB_DIR = Path(__file__).resolve().parent
DATA_REPO_DIR = WEB_DIR.parent / "data"
DEFAULT_USERS_FILE = WEB_DIR / "users.properties"
HASH_NAME = "pbkdf2_sha256"
HASH_ITERATIONS = 600_000
SESSION_COOKIE = "bh_session"
SESSION_SECONDS = 8 * 60 * 60
MAX_REQUEST_BYTES = 4096
SESSIONS = {}
SESSIONS_LOCK = threading.Lock()


def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, HASH_ITERATIONS)
    return "$".join(
        (
            HASH_NAME,
            str(HASH_ITERATIONS),
            base64.urlsafe_b64encode(salt).decode("ascii").rstrip("="),
            base64.urlsafe_b64encode(derived).decode("ascii").rstrip("="),
        )
    )


def verify_password(password, encoded):
    try:
        algorithm, iterations, salt_text, expected_text = encoded.split("$", 3)
        if algorithm != HASH_NAME:
            return False
        iterations = int(iterations)
        if iterations < 100_000 or iterations > 2_000_000:
            return False
        salt = base64.urlsafe_b64decode(salt_text + "=" * (-len(salt_text) % 4))
        expected = base64.urlsafe_b64decode(expected_text + "=" * (-len(expected_text) % 4))
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def read_users(users_file):
    users = {}
    with users_file.open(encoding="utf-8") as file:
        for line_number, raw_line in enumerate(file, start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            email, separator, encoded = line.partition("=")
            email = email.strip().lower()
            encoded = encoded.strip()
            if not separator or not email or not encoded or email in users:
                raise ValueError(f"Invalid or duplicate entry in {users_file}:{line_number}")
            users[email] = encoded
    return users


def save_user(users_file, email, encoded):
    users_file.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    if users_file.exists():
        lines = users_file.read_text(encoding="utf-8").splitlines()
    replacement = f"{email}={encoded}"
    updated = []
    found = False
    for line in lines:
        if line.strip() and not line.lstrip().startswith("#"):
            existing_email = line.partition("=")[0].strip().lower()
            if existing_email == email:
                if not found:
                    updated.append(replacement)
                    found = True
                continue
        updated.append(line)
    if not found:
        updated.append(replacement)

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=users_file.parent, delete=False
        ) as file:
            temp_path = Path(file.name)
            os.chmod(temp_path, 0o600)
            file.write("\n".join(updated) + "\n")
        os.replace(temp_path, users_file)
        os.chmod(users_file, 0o600)
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def add_user(users_file, email):
    email = email.strip().lower()
    if "@" not in email or any(character.isspace() for character in email):
        raise ValueError("Enter a valid email address.")
    password = getpass.getpass("Password (12+ characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if len(password) < 12:
        raise ValueError("Password must contain at least 12 characters.")
    if password != confirmation:
        raise ValueError("Passwords do not match.")
    save_user(users_file, email, password_hash(password))
    print(f"Saved password hash for {email} in {users_file}")


def current_session(handler):
    if not getattr(handler, "users_file", DEFAULT_USERS_FILE).is_file():
        return "local@blogharness"
    cookie_header = handler.headers.get("Cookie", "")
    token = ""
    for item in cookie_header.split(";"):
        key, separator, value = item.strip().partition("=")
        if separator and key == SESSION_COOKIE:
            token = value
            break
    if not token:
        return None
    now = time.time()
    with SESSIONS_LOCK:
        for session_token, (_, expires_at) in list(SESSIONS.items()):
            if expires_at <= now:
                del SESSIONS[session_token]
        session = SESSIONS.get(token)
    return session[0] if session else None


class DashboardHandler(SimpleHTTPRequestHandler):
    server_version = "BlogHarnessLocal/1.0"

    def __init__(self, *args, users_file, **kwargs):
        self.users_file = users_file
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def log_message(self, format_string, *args):
        # Avoid writing login request details or user data to access logs.
        if self.path.startswith("/auth/"):
            return
        super().log_message(format_string, *args)

    def send_json(self, status, payload, headers=None):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if headers:
            for name, value in headers:
                self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def send_login_redirect(self):
        next_path = self.path if self.path.startswith("/") and not self.path.startswith("//") else "/"
        location = f"/login.html?next={quote(next_path, safe='')}"
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        path_parts = Path(path).parts
        if path.endswith((".py", ".pyc", ".properties")) or any(
            part.startswith(".") for part in path_parts
        ):
            self.send_error(404)
            return
        if path == "/auth/session":
            email = current_session(self)
            if not email:
                self.send_json(401, {"authenticated": False})
                return
            self.send_json(200, {"authenticated": True, "email": email})
            return

        if path == "/api/analytics":
            if not current_session(self):
                self.send_json(401, {"authenticated": False})
                return
            self.send_json(200, build_analytics_payload())
            return

        if path == "/api/analytics/file":
            if not current_session(self):
                self.send_json(401, {"authenticated": False})
                return
            query_str = urlsplit(self.path).query
            fname = ""
            for part in query_str.split("&"):
                k, _, v = part.partition("=")
                if k == "name":
                    fname = unquote(v).strip()
            if (
                not fname
                or "/" in fname
                or "\\" in fname
                or fname.startswith(".")
                or not fname.endswith((".json", ".md"))
            ):
                self.send_json(400, {"error": "Invalid file name"})
                return
            fpath = DATA_REPO_DIR / fname
            if not fpath.is_file():
                self.send_json(404, {"error": "File not found"})
                return
            raw_text = fpath.read_text(encoding="utf-8", errors="ignore")
            self.send_json(200, {"name": fname, "content": raw_text})
            return

        if path == "/login.html":
            if current_session(self):
                self.send_response(303)
                self.send_header("Location", "/")
                self.end_headers()
                return
            return super().do_GET()

        if path in (
            "/app.js",
            "/styles.css",
            "/favicon.svg",
            "/favicon.ico",
            "/favicon-32x32.png",
            "/favicon-16x16.png",
            "/favicon-512x512.png",
            "/apple-touch-icon.png",
            "/favicon-3d.ico",
            "/favicon-3d-32x32.png",
            "/favicon-3d-512x512.png",
            "/apple-touch-icon-3d.png",
        ):
            return super().do_GET()

        if not current_session(self):
            if "application/json" in self.headers.get("Accept", ""):
                self.send_json(401, {"authenticated": False})
                return
            return self.send_login_redirect()
        return super().do_GET()

    def do_POST(self):
        path = urlsplit(self.path).path
        if path not in ("/auth/login", "/auth/logout"):
            self.send_json(404, {"error": "Not found"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid request"})
            return
        if content_length < 0 or content_length > MAX_REQUEST_BYTES:
            self.send_json(413, {"error": "Request too large"})
            return

        if path == "/auth/logout":
            token = self.session_token()
            if token:
                with SESSIONS_LOCK:
                    SESSIONS.pop(token, None)
            self.send_json(
                200,
                {"authenticated": False},
                [("Set-Cookie", f"{SESSION_COOKIE}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0")],
            )
            return

        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Expected JSON"})
            return
        try:
            payload = json.loads(self.rfile.read(content_length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"error": "Invalid request"})
            return
        if not isinstance(payload, dict):
            self.send_json(400, {"error": "Invalid request"})
            return

        email = payload.get("email")
        password = payload.get("password")
        if not isinstance(email, str) or not isinstance(password, str):
            self.send_json(400, {"error": "Enter your email and password."})
            return
        email = email.strip().lower()
        try:
            encoded = read_users(self.users_file).get(email)
        except (OSError, ValueError):
            self.send_json(500, {"error": "User credentials are unavailable. Check users.properties."})
            return
        if not encoded or not verify_password(password, encoded):
            self.send_json(401, {"error": "Email or password is incorrect."})
            return

        token = secrets.token_urlsafe(32)
        with SESSIONS_LOCK:
            SESSIONS[token] = (email, time.time() + SESSION_SECONDS)
        self.send_json(
            200,
            {"authenticated": True},
            [
                (
                    "Set-Cookie",
                    f"{SESSION_COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_SECONDS}",
                )
            ],
        )

    def session_token(self):
        for item in self.headers.get("Cookie", "").split(";"):
            key, separator, value = item.strip().partition("=")
            if separator and key == SESSION_COOKIE:
                return value
        return ""


def build_analytics_payload():
    files = []
    latest_channel_stats = None
    latest_trends = None
    if DATA_REPO_DIR.is_dir():
        for p in sorted(DATA_REPO_DIR.iterdir(), reverse=True):
            if not p.is_file() or p.name.startswith(".") or not p.name.endswith((".json", ".md")):
                continue
            category = "other"
            if p.name.startswith("creator_advisor_channel_stats_"):
                category = "channel_stats"
            elif p.name.startswith("creator_advisor_trends_"):
                category = "trends"
            elif p.name.startswith("serp_analysis_"):
                category = "serp"
            elif p.name.startswith("naver_mate_"):
                category = "mate"
            elif p.name == "DATA_GUIDE_AND_SCHEMA.md":
                category = "guide"
            files.append({
                "name": p.name,
                "category": category,
                "format": "json" if p.name.endswith(".json") else "md",
                "size": p.stat().st_size,
            })
            if category == "channel_stats" and p.name.endswith(".json") and latest_channel_stats is None:
                try:
                    latest_channel_stats = json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    pass
            if category == "trends" and p.name.endswith(".json") and latest_trends is None:
                try:
                    raw_t = json.loads(p.read_text(encoding="utf-8"))
                    latest_trends = {
                        "target_date": raw_t.get("target_date"),
                        "channel_id": raw_t.get("channel_id"),
                        "interest_categories": raw_t.get("interest_categories", []),
                        "category_inflow_ranks": (raw_t.get("category_inflow_ranks") or [])[:12],
                        "main_inflow_referrer_domains": (raw_t.get("main_inflow_referrer_domains") or [])[:5],
                        "main_inflow_contents": (raw_t.get("main_inflow_contents") or [])[:10],
                        "sample_category_queries": {
                            cat: ((raw_t.get("category_queries") or {}).get(cat) or [])[:10]
                            for cat in (raw_t.get("interest_categories") or [])[:4]
                        },
                    }
                except Exception:
                    pass
    return {
        "files": files,
        "latest_channel_stats": latest_channel_stats,
        "latest_trends": latest_trends,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--users-file", type=Path, default=DEFAULT_USERS_FILE)
    parser.add_argument("--add-user", metavar="EMAIL", help="Add or replace a local dashboard account")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: localhost only)")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()

    if args.add_user:
        add_user(args.users_file, args.add_user)
        return
    if args.users_file.is_file():
        try:
            users = read_users(args.users_file)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        if not users:
            parser.error(f"{args.users_file} has no accounts; add one with --add-user EMAIL.")
    else:
        print(f"[INFO] {args.users_file.name} not found — running in local auto-authenticated mode (127.0.0.1).")

    handler = partial(DashboardHandler, users_file=args.users_file)
    server = ThreadingHTTPServer((args.host, args.port), handler)
    print(f"Dashboard available at http://{args.host}:{args.port}/ (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping dashboard server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
