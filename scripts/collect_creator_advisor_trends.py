#!/usr/bin/env python3
"""
네이버 크리에이터 어드바이저 트렌드 리포트 수집기
- URL: https://creator-advisor.naver.com/naver_blog/lifenknow/trends
- 인증 방식:
  1) Chrome 원격 디버깅(127.0.0.1:9222 / DevToolsActivePort)에서 최신 네이버 로그인 쿠키 자동 추출 및 캐싱
  2) Chrome이 닫혀 있어도 캐시된 쿠키(.ca_cookies.json)가 유효하면 즉시 API 수집
- 출력: /Users/pkh/.gemini/antigravity/scratch/blogHarness/data/creator_advisor_trends_YYYYMMDD.md
"""
from __future__ import annotations

import argparse
import base64
import datetime
import hashlib
import hmac
import json
import os
import random
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
COOKIE_CACHE_PATH = DATA_DIR / ".ca_cookies.json"
COOKIE_LIFENKNOW_BACKUP_PATH = DATA_DIR / ".ca_cookies_lifenknow.json"

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

CHANNEL_ID = "lifenknow"
CHANNEL_NAME = "궁금증 해결소"
SERVICE = "naver_blog"
TRENDS_URL = f"https://creator-advisor.naver.com/{SERVICE}/{CHANNEL_ID}/trends"
API_BASE = "https://creator-advisor.naver.com/api/v6"

DEFAULT_INTEREST_CATEGORIES = [
    "요리·레시피",
    "IT·컴퓨터",
    "패션·미용",
    "비즈니스·경제",
    "영화",
    "게임",
    "국내여행",
    "세계여행",
]

AGE_LABELS = {
    "": "전체 연령대",
    "01": "0-12세",
    "02": "13-18세",
    "03": "19-24세",
    "04": "25-29세",
    "05": "30-34세",
    "06": "35-39세",
    "07": "40-44세",
    "08": "45-49세",
    "09": "50-54세",
    "10": "55-59세",
    "11": "60세-",
}

GENDER_LABELS = {
    "f": "여자",
    "m": "남자",
    "": "전체",
}


def _get_cdp_ws_endpoint(timeout: float = 3.0) -> tuple[int, str] | None:
    """DevToolsActivePort 파일(macOS/Linux/Windows) 또는 http://127.0.0.1:9222/json/version 에서 실제 연결 가능한 (port, ws_path) 반환."""
    cand_files = [
        Path.home() / "Library/Application Support/Google/Chrome/DevToolsActivePort",
        Path.home() / ".config/google-chrome/DevToolsActivePort",
        Path.home() / ".config/chromium/DevToolsActivePort",
        BASE_DIR / ".chrome_profile/DevToolsActivePort",
    ]
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        cand_files.append(Path(local_app_data) / "Google/Chrome/User Data/DevToolsActivePort")
    for port_file in cand_files:
        try:
            if port_file.exists():
                lines = port_file.read_text(encoding="utf-8").strip().splitlines()
                if len(lines) >= 2:
                    p_cand = int(lines[0].strip())
                    ws_cand = lines[1].strip()
                    with socket.create_connection(("127.0.0.1", p_cand), timeout=1.5):
                        pass
                    return p_cand, ws_cand
        except Exception:
            continue
    try:
        with urllib.request.urlopen("http://127.0.0.1:9222/json/version", timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        ws_url = data.get("webSocketDebuggerUrl", "")
        if ws_url.startswith("ws://"):
            rest = ws_url[len("ws://") :]
            host_port, path_part = rest.split("/", 1)
            port = int(host_port.split(":")[1]) if ":" in host_port else 9222
            return port, "/" + path_part
    except Exception:
        pass
    return None


_GLOBAL_CDP_SESSION: "CDPTabSession | None" = None


def get_cdp_session() -> "CDPTabSession":
    global _GLOBAL_CDP_SESSION
    if _GLOBAL_CDP_SESSION is None:
        _GLOBAL_CDP_SESSION = CDPTabSession()
    return _GLOBAL_CDP_SESSION


class CDPTabSession:
    """단일 CDP WebSocket 연결로 멀티 프로필 쿠키 탐색 및 열려 있는 creator-advisor 탭 내부 fetch()를 수행."""

    def __init__(self, timeout: float = 45.0) -> None:
        self.sock: socket.socket | None = None
        self.buf: bytes = b""
        self.session_id: str | None = None
        self.target_url: str = ""
        self.msg_id: int = 1
        self.cookies: list[dict] = []
        self.owner_ctx_id: str | None = None
        self.owner_tabs: list[dict] = []
        self.stat_tabs: list[dict] = []
        self.spa_headers: dict[str, str] = {}
        self.ca_spa_net_log: list[dict] = []
        self._connect(timeout=timeout)

    def _ws_send(self, obj: dict) -> None:
        if not self.sock:
            raise RuntimeError("No CDP socket")
        payload = json.dumps(obj).encode("utf-8")
        mask = os.urandom(4)
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(length.to_bytes(2, "big"))
        else:
            header.append(0x80 | 127)
            header.extend(length.to_bytes(8, "big"))
        header.extend(mask)
        masked = bytearray(payload[i] ^ mask[i % 4] for i in range(length))
        self.sock.sendall(header + masked)

    def _ws_send_pong(self, payload: bytes = b"") -> None:
        if not self.sock:
            return
        mask = os.urandom(4)
        header = bytearray([0x8A, 0x80 | (len(payload) & 0x7F)])
        header.extend(mask)
        masked = bytearray(payload[i] ^ mask[i % 4] for i in range(len(payload)))
        try:
            self.sock.sendall(header + masked)
        except Exception:
            pass

    def _ws_recv(self) -> dict | None:
        if not self.sock:
            return None
        fragments: list[bytes] = []
        while True:
            while len(self.buf) < 2:
                chunk = self.sock.recv(65536)
                if not chunk:
                    return None
                self.buf += chunk
            b0, b1 = self.buf[0], self.buf[1]
            fin = (b0 & 0x80) != 0
            opcode = b0 & 0x0F
            masked_flag = (b1 & 0x80) != 0
            length = b1 & 0x7F
            idx = 2
            if length == 126:
                while len(self.buf) < idx + 2:
                    chunk = self.sock.recv(65536)
                    if not chunk:
                        return None
                    self.buf += chunk
                length = int.from_bytes(self.buf[idx : idx + 2], "big")
                idx += 2
            elif length == 127:
                while len(self.buf) < idx + 8:
                    chunk = self.sock.recv(65536)
                    if not chunk:
                        return None
                    self.buf += chunk
                length = int.from_bytes(self.buf[idx : idx + 8], "big")
                idx += 8
            if masked_flag:
                idx += 4
            while len(self.buf) < idx + length:
                chunk = self.sock.recv(65536)
                if not chunk:
                    return None
                self.buf += chunk
            payload = self.buf[idx : idx + length]
            self.buf = self.buf[idx + length :]

            if opcode == 0x8:  # close
                return None
            elif opcode == 0x9:  # ping
                self._ws_send_pong(payload)
                continue
            elif opcode == 0xA:  # pong
                continue
            elif opcode in (0x1, 0x0):
                fragments.append(payload)
                if fin:
                    full_bytes = b"".join(fragments)
                    fragments.clear()
                    return json.loads(full_bytes.decode("utf-8", errors="replace"))

    def _call(self, method: str, params: dict | None = None, session_id: str | None = None) -> dict:
        self.msg_id += 1
        req_id = self.msg_id
        pkt: dict = {"id": req_id, "method": method}
        if params:
            pkt["params"] = params
        if session_id:
            pkt["sessionId"] = session_id
        self._ws_send(pkt)
        while True:
            msg = self._ws_recv()
            if not msg:
                return {}
            if msg.get("id") == req_id:
                return msg.get("result") or {}

    def _check_cookies_own_channel(self, cookies: list[dict], target_channel: str = CHANNEL_ID) -> tuple[bool, list[str], list[dict]]:
        clean_cookies = self._filter_naver_root_cookies(cookies)
        hdr = "; ".join(f"{c['name']}={c['value']}" for c in clean_cookies)
        try:
            req = urllib.request.Request(
                f"{API_BASE}/accounts/channels",
                headers={
                    "Cookie": hdr,
                    "Referer": f"https://creator-advisor.naver.com/{SERVICE}/{target_channel}/inflow-analysis",
                    "User-Agent": DEFAULT_USER_AGENT,
                    "Accept": "application/json, text/plain, */*",
                },
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="ignore"))
            raw_channels = [
                item for item in (data.get("data") or [])
                if isinstance(item, dict) and item.get("channelId")
            ]
            ch_list = [
                f"{item.get('channelId')}({item.get('channelName')}, service={item.get('service')}, user={item.get('userId')})"
                for item in raw_channels
            ]
            owns = any(item.get("channelId") == target_channel for item in raw_channels)
            return owns, ch_list, raw_channels
        except Exception as e:
            return False, [f"err:{e}"], []

    @staticmethod
    def _filter_naver_root_cookies(cookies: list[dict]) -> list[dict]:
        return [
            c for c in cookies
            if "name" in c and "value" in c
            and c.get("domain") in (".naver.com", "naver.com")
            and c.get("name") not in ("__ca_key", "CA_KEY", "JSESSIONID")
        ]

    def _register_profile_channels(self, clean_cookies: list[dict], raw_channels: list[dict], ctx_id: str | None) -> None:
        if not hasattr(self, "channel_cookies_map"):
            self.channel_cookies_map: dict[str, list[dict]] = {}
        if not hasattr(self, "discovered_channels"):
            self.discovered_channels: dict[str, dict] = {}
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        registry_path = DATA_DIR / ".ca_channels.json"
        existing_reg: dict[str, dict] = {}
        if registry_path.exists():
            try:
                existing_reg = json.loads(registry_path.read_text(encoding="utf-8"))
            except Exception:
                existing_reg = {}
        for item in raw_channels:
            ch_id = item.get("channelId")
            if not ch_id:
                continue
            cookie_file = DATA_DIR / f".ca_cookies_{ch_id}.json"
            cookie_file.write_text(json.dumps(clean_cookies, ensure_ascii=False, indent=2), encoding="utf-8")
            self.channel_cookies_map[ch_id] = clean_cookies
            info_entry = {
                "channelId": ch_id,
                "channelName": item.get("channelName", ""),
                "service": item.get("service", "naver_blog"),
                "userId": item.get("userId") or item.get("channelOwnerId") or "",
                "channelStatus": item.get("channelStatus", ""),
                "browserContextId": ctx_id or "default",
                "cookieFile": cookie_file.name,
                "updatedAt": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
            self.discovered_channels[ch_id] = info_entry
            existing_reg[ch_id] = info_entry
        if existing_reg:
            registry_path.write_text(json.dumps(existing_reg, ensure_ascii=False, indent=2), encoding="utf-8")

    def _connect(self, timeout: float = 45.0) -> None:
        self.channel_cookies_map = {}
        self.discovered_channels = {}
        info = _get_cdp_ws_endpoint(timeout=5.0)
        if not info:
            print("[CDP] DevToolsActivePort를 찾을 수 없습니다.", file=sys.stderr)
            return
        port, ws_path = info
        try:
            sock = socket.create_connection(("127.0.0.1", port), timeout=timeout)
            sock.settimeout(timeout)
            key = base64.b64encode(os.urandom(16)).decode("ascii")
            handshake = (
                f"GET {ws_path} HTTP/1.1\r\n"
                f"Host: 127.0.0.1:{port}\r\n"
                f"Upgrade: websocket\r\n"
                f"Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: {key}\r\n"
                f"Sec-WebSocket-Version: 13\r\n\r\n"
            )
            sock.sendall(handshake.encode("ascii"))
            resp = b""
            while b"\r\n\r\n" not in resp:
                chunk = sock.recv(4096)
                if not chunk:
                    sock.close()
                    return
                resp += chunk
            self.sock = sock
            self.buf = resp.split(b"\r\n\r\n", 1)[1]

            t_res = self._call("Target.getTargets")
            infos = t_res.get("targetInfos", [])
            pages = [t for t in infos if t.get("type") == "page"]
            ca_lifenknow = [
                t for t in pages
                if "creator-advisor.naver.com" in t.get("url", "") and CHANNEL_ID in t.get("url", "")
            ]
            ca_any = [
                t for t in pages
                if "creator-advisor.naver.com" in t.get("url", "") and t not in ca_lifenknow
            ]
            naver_any = [
                t for t in pages
                if "naver.com" in t.get("url", "") and t not in ca_lifenknow and t not in ca_any
            ]
            ordered_pages = ca_lifenknow + ca_any + naver_any + [
                t for t in pages if t not in ca_lifenknow and t not in ca_any and t not in naver_any
            ]
            self.stat_tabs = [
                t for t in pages
                if any(k in t.get("url", "") for k in ("blog.stat.naver.com", "admin.blog.naver.com"))
            ]
            print(
                f"[CDP] 열린 페이지 탭 {len(pages)}개 확인 (creator-advisor: {len(ca_lifenknow) + len(ca_any)}개, blog.stat: {len(self.stat_tabs)}개)",
                file=sys.stderr,
            )

            seen_aut: set[str] = set()
            fallback_cookies: list[dict] = []

            # 1단계: 모든 BrowserContext에 대해 Storage.getCookies로 전체 프로필 스캔
            ctx_ids: list[str | None] = []
            for t in ordered_pages + infos:
                cid = t.get("browserContextId")
                if cid and cid not in ctx_ids:
                    ctx_ids.append(cid)
            b_res = self._call("Target.getBrowserContexts")
            for cid in b_res.get("browserContextIds", []):
                if cid and cid not in ctx_ids:
                    ctx_ids.append(cid)
            ctx_ids.append(None)

            for cid in ctx_ids:
                s_res = self._call("Storage.getCookies", {"browserContextId": cid} if cid else {})
                all_c = s_res.get("cookies", [])
                naver_c = self._filter_naver_root_cookies(all_c)
                aut_val = next((c.get("value", "") for c in naver_c if c.get("name") == "NID_AUT"), "")
                if not aut_val or aut_val in seen_aut:
                    continue
                seen_aut.add(aut_val)
                if not fallback_cookies:
                    fallback_cookies = naver_c
                owns, ch_list, raw_channels = self._check_cookies_own_channel(naver_c, CHANNEL_ID)
                print(f"[CDP] 프로필(ctx={cid or 'default'}) 쿠키 검증: channels={ch_list}", file=sys.stderr)
                if raw_channels:
                    self._register_profile_channels(naver_c, raw_channels, cid)
                if owns:
                    self.cookies = naver_c
                    self.owner_ctx_id = cid
                    self.owner_tabs = [p for p in ordered_pages if p.get("browserContextId") == cid]
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    COOKIE_CACHE_PATH.write_text(json.dumps(naver_c, ensure_ascii=False, indent=2), encoding="utf-8")

            # 2단계: 열린 탭에서도 누락된 프로필 쿠키가 있는지 추가 확인
            for pt in ordered_pages:
                tid = pt.get("targetId")
                t_url = pt.get("url", "")
                if not tid:
                    continue
                att = self._call("Target.attachToTarget", {"targetId": tid, "flatten": True})
                sid = att.get("sessionId")
                if not sid:
                    continue
                c_res = self._call(
                    "Network.getCookies",
                    {
                        "urls": [
                            "https://creator-advisor.naver.com",
                            "https://naver.com",
                        ]
                    },
                    session_id=sid,
                )
                tab_cookies = self._filter_naver_root_cookies(c_res.get("cookies", []))
                aut_val = next((c.get("value", "") for c in tab_cookies if c.get("name") == "NID_AUT"), "")
                if not aut_val or aut_val in seen_aut:
                    continue
                seen_aut.add(aut_val)
                if not fallback_cookies:
                    fallback_cookies = tab_cookies
                owns, ch_list, raw_channels = self._check_cookies_own_channel(tab_cookies, CHANNEL_ID)
                print(f"[CDP] 탭 쿠키 검증 ({t_url[:50]}): channels={ch_list}", file=sys.stderr)
                if raw_channels:
                    self._register_profile_channels(tab_cookies, raw_channels, pt.get("browserContextId"))
                if owns and not self.cookies:
                    self.cookies = tab_cookies
                    self.owner_ctx_id = pt.get("browserContextId")
                    self.owner_tabs = [p for p in ordered_pages if p.get("browserContextId") == self.owner_ctx_id]
                    DATA_DIR.mkdir(parents=True, exist_ok=True)
                    COOKIE_CACHE_PATH.write_text(json.dumps(tab_cookies, ensure_ascii=False, indent=2), encoding="utf-8")

            if not self.cookies and fallback_cookies:
                self.cookies = fallback_cookies
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                COOKIE_CACHE_PATH.write_text(json.dumps(fallback_cookies, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[CDP] 연결/탐색 중 예외 발생: {e}", file=sys.stderr)
            self.close()

    def inspect_stat_tabs(self) -> list[dict]:
        """열려 있는 blog.stat.naver.com 탭(예: 탭 8)의 DOM, 리소스, JS 번들 API 목록을 읽기 전용으로 점검."""
        results: list[dict] = []
        if not self.sock:
            return results
        for st in getattr(self, "stat_tabs", []) or []:
            u_st = st.get("url", "")
            if u_st.endswith("/blog/stat"):
                continue
            tid = st.get("targetId")
            if not tid:
                continue
            att = self._call("Target.attachToTarget", {"targetId": tid, "flatten": True})
            sid = att.get("sessionId")
            if not sid:
                continue
            expr = """
            (function() {
                const resList = performance.getEntriesByType('resource')
                    .map(r => ({name: r.name, type: r.initiatorType, status: r.responseStatus}))
                    .filter(r => r.name.includes('api') || r.type === 'xmlhttprequest' || r.type === 'fetch');
                const links = Array.from(document.querySelectorAll('a[href]'))
                    .map(a => ({text: (a.innerText || '').trim().slice(0, 30), href: a.getAttribute('href')}))
                    .filter(x => x.href && !x.href.startsWith('javascript'))
                    .slice(0, 40);
                const scripts = Array.from(document.querySelectorAll('script[src]')).map(s => s.src);
                return {
                    href: location.href,
                    title: document.title,
                    bodySample: document.body ? document.body.innerText.slice(0, 500).replace(/\\s+/g, ' ') : '',
                    resList,
                    links,
                    scripts,
                    sessionId: """ + json.dumps(sid) + """
                };
            })()
            """
            ev = self._call(
                "Runtime.evaluate",
                {"expression": expr, "awaitPromise": False, "returnByValue": True},
                session_id=sid,
            )
            val = ev.get("result", {}).get("value")
            if isinstance(val, dict):
                api_patterns: list[str] = []
                api_contexts: list[str] = []
                for sc_url in val.get("scripts") or []:
                    if not isinstance(sc_url, str) or not sc_url.startswith("http"):
                        continue
                    try:
                        req_sc = urllib.request.Request(sc_url, headers={"User-Agent": DEFAULT_USER_AGENT})
                        with urllib.request.urlopen(req_sc, timeout=5) as r_sc:
                            txt = r_sc.read().decode("utf-8", errors="ignore")
                        for m in re.findall(r'["\'`](/[a-zA-Z0-9_/-]*(?:api|stat|blog|cv|rank|referer|search|inflow)[a-zA-Z0-9_/${}.-]*)["\'`]', txt):
                            if m not in api_patterns and len(api_patterns) < 80:
                                api_patterns.append(m)
                                idx = txt.find(m)
                                if idx >= 0 and len(api_contexts) < 25:
                                    api_contexts.append(txt[max(0, idx - 80):idx + 180])
                    except Exception:
                        pass
                val["apiPatterns"] = api_patterns
                val["apiContexts"] = api_contexts
                sample_responses: list[dict] = []
                for r_entry in (val.get("resList") or [])[:4]:
                    r_url = r_entry.get("name", "")
                    if r_url.startswith("http"):
                        s_res = self.fetch_json(r_url, session_id=sid)
                        if s_res is not None:
                            sample_responses.append({"url": r_url, "res": str(s_res)[:500]})
                val["sampleResponses"] = sample_responses
                results.append(val)
                print(
                    f"[CDP] 열린 blog.stat 탭 점검: href={val.get('href')}, body={val.get('bodySample', '')[:250]}",
                    file=sys.stderr,
                )
                print(
                    f"[CDP] blog.stat resList={json.dumps(val.get('resList'), ensure_ascii=False)[:1000]}",
                    file=sys.stderr,
                )
                if sample_responses:
                    print(
                        f"[CDP] blog.stat sampleResponses={json.dumps(sample_responses, ensure_ascii=False)[:1200]}",
                        file=sys.stderr,
                    )
                print(
                    f"[CDP] blog.stat links={json.dumps(val.get('links'), ensure_ascii=False)[:1000]}",
                    file=sys.stderr,
                )
                print(
                    f"[CDP] blog.stat apis={api_patterns[:50]}",
                    file=sys.stderr,
                )
                if api_contexts:
                    print(
                        f"[CDP] blog.stat apiContexts={json.dumps(api_contexts[:12], ensure_ascii=False)[:1500]}",
                        file=sys.stderr,
                    )
        return results

    def ensure_ca_tab(self, service: str = SERVICE, channel_id: str = CHANNEL_ID) -> bool:
        """열려 있는 creator-advisor 탭이 없으면 소유자 프로필 탭에서 creator-advisor 페이지를 열어 세션을 초기화."""
        if not self.sock:
            return False
        if getattr(self, "_ca_tab_initialized", False) and self.session_id:
            return True
        if getattr(self, "stat_tabs", None):
            self.stat_tab_readouts = self.inspect_stat_tabs()
        target_ca_url = f"https://creator-advisor.naver.com/{service}/{channel_id}/inflow-analysis"
        cand_tabs = getattr(self, "owner_tabs", []) or []
        chosen_tab = None
        for pt in cand_tabs:
            u = pt.get("url", "")
            if any(k in u for k in ("creator-advisor.naver.com", "blog.stat.naver.com/blog/stat", "developers.naver.com")):
                chosen_tab = pt
                break
        if not chosen_tab and cand_tabs:
            chosen_tab = cand_tabs[0]
        if not chosen_tab:
            return False
        tid = chosen_tab.get("targetId")
        orig_url = chosen_tab.get("url", "")
        att = self._call("Target.attachToTarget", {"targetId": tid, "flatten": True})
        sid = att.get("sessionId")
        if not sid:
            return False
        print(f"[CDP] 브라우저 탭 내부 세션 초기화 이동: {orig_url[:50]} -> {target_ca_url}", file=sys.stderr)
        self._restore_sid = sid
        self._restore_url = "https://developers.naver.com/docs/serviceapi/datalab/search/search.md"

        # 기존 __ca_key 쿠키 삭제 및 fetch/XHR 후킹 스크립트 주입
        for cname in ("__ca_key", "CA_KEY"):
            for dom in ("creator-advisor.naver.com", ".naver.com"):
                self._call("Network.deleteCookies", {"name": cname, "domain": dom}, session_id=sid)
        self._call("Page.enable", {}, session_id=sid)
        hook_js = """
        window.__ca_net_log = [];
        const _origFetch = window.fetch;
        window.fetch = async function(input, init) {
            const url = typeof input === 'string' ? input : (input && input.url ? input.url : String(input));
            const method = (init && init.method) || 'GET';
            let reqHeaders = {};
            if (init && init.headers) {
                if (init.headers instanceof Headers) {
                    init.headers.forEach((v, k) => { reqHeaders[k] = v; });
                } else if (typeof init.headers === 'object') {
                    reqHeaders = Object.assign({}, init.headers);
                }
            }
            const resp = await _origFetch.apply(this, arguments);
            if (url.includes('/api/') || url.includes('stat')) {
                try {
                    const clone = resp.clone();
                    const text = await clone.text();
                    window.__ca_net_log.push({type: 'fetch', url, method, reqHeaders, status: resp.status, body: text.slice(0, 600)});
                } catch (e) {
                    window.__ca_net_log.push({type: 'fetch', url, method, reqHeaders, status: resp.status, err: String(e)});
                }
            }
            return resp;
        };
        const _origOpen = XMLHttpRequest.prototype.open;
        const _origSend = XMLHttpRequest.prototype.send;
        const _origSetHeader = XMLHttpRequest.prototype.setRequestHeader;
        XMLHttpRequest.prototype.open = function(method, url) {
            this.__ca_method = method;
            this.__ca_url = String(url);
            this.__ca_headers = {};
            return _origOpen.apply(this, arguments);
        };
        XMLHttpRequest.prototype.setRequestHeader = function(k, v) {
            if (this.__ca_headers) this.__ca_headers[k] = v;
            return _origSetHeader.apply(this, arguments);
        };
        XMLHttpRequest.prototype.send = function() {
            this.addEventListener('loadend', () => {
                const u = this.__ca_url || '';
                if (u.includes('/api/') || u.includes('stat')) {
                    window.__ca_net_log.push({
                        type: 'xhr',
                        url: u,
                        method: this.__ca_method || 'GET',
                        reqHeaders: this.__ca_headers || {},
                        status: this.status,
                        body: (this.responseText || '').slice(0, 600)
                    });
                }
            });
            return _origSend.apply(this, arguments);
        };
        """
        self._call("Page.addScriptToEvaluateOnNewDocument", {"source": hook_js}, session_id=sid)
        if orig_url == target_ca_url:
            self._call("Page.reload", {"ignoreCache": False}, session_id=sid)
        else:
            self._call("Page.navigate", {"url": target_ca_url}, session_id=sid)
        import time
        time.sleep(4.5)
        diag_expr = """
        (function() {
            const apis = performance.getEntriesByType('resource')
                .filter(r => r.name.includes('/api/'))
                .map(r => ({name: r.name, status: r.responseStatus}));
            const sc = document.querySelector('script[src*="index-"]');
            return {
                href: location.href,
                title: document.title,
                bodyText: document.body ? document.body.innerText.slice(0, 350).replace(/\\s+/g, ' ') : '',
                apis,
                netLog: window.__ca_net_log || [],
                indexScriptSrc: sc && sc.src ? sc.src : '',
            };
        })()
        """
        diag = self._call(
            "Runtime.evaluate",
            {
                "expression": diag_expr,
                "awaitPromise": False,
                "returnByValue": True,
            },
            session_id=sid,
        )
        diag_val = diag.get("result", {}).get("value") or {}
        self.ca_spa_net_log = diag_val.get("netLog") or []
        for entry in self.ca_spa_net_log:
            rh = entry.get("reqHeaders")
            if isinstance(rh, dict) and rh:
                for hk, hv in rh.items():
                    if isinstance(hk, str) and isinstance(hv, str):
                        self.spa_headers[hk] = hv
        pe_fe_def = ""
        idx_src = diag_val.get("indexScriptSrc", "")
        if idx_src and idx_src.startswith("http"):
            try:
                req_idx = urllib.request.Request(idx_src, headers={"User-Agent": DEFAULT_USER_AGENT})
                with urllib.request.urlopen(req_idx, timeout=5) as r_idx:
                    txt_idx = r_idx.read().decode("utf-8", errors="ignore")
                pos_v6 = txt_idx.find("/api/v6")
                if pos_v6 >= 0:
                    pe_fe_def = txt_idx[max(0, pos_v6 - 350):pos_v6 + 350]
            except Exception as ex_idx:
                pe_fe_def = f"err:{ex_idx}"
        print(
            f"[CDP] 탭 로드 상태: href={diag_val.get('href')}, body={diag_val.get('bodyText', '')[:180]}",
            file=sys.stderr,
        )
        print(f"[CDP] SPA apis(perf): {json.dumps(diag_val.get('apis') or [], ensure_ascii=False)[:1000]}", file=sys.stderr)
        print(f"[CDP] SPA netLog: {json.dumps(self.ca_spa_net_log, ensure_ascii=False)[:1200]}", file=sys.stderr)
        if pe_fe_def:
            print(f"[CDP] SPA pe/fe 정의: {pe_fe_def[:500]}", file=sys.stderr)
        self.session_id = sid
        self.target_url = target_ca_url
        self._ca_tab_initialized = True
        return True

    def fetch_json(self, url: str, extra_headers: dict[str, str] | None = None, session_id: str | None = None) -> dict | None:
        target_sid = session_id or self.session_id
        if not self.sock or not target_sid:
            return None
        try:
            hdrs = {"Accept": "application/json, text/plain, */*"}
            if self.spa_headers:
                hdrs.update(self.spa_headers)
            if extra_headers:
                hdrs.update(extra_headers)
            js_expr = (
                f"(() => {{ const ac = new AbortController(); setTimeout(() => ac.abort(), 5000); "
                f"return fetch({json.dumps(url)}, {{"
                f"credentials: 'include', signal: ac.signal, "
                f"headers: {json.dumps(hdrs)}"
                f"}}).then(async r => {{ const d = await r.json().catch(() => ({{}})); d._http_status = r.status; return d; }})"
                f".catch(e => ({{_err: String(e), _http_status: 599}})); }})()"
            )
            res = self._call(
                "Runtime.evaluate",
                {
                    "expression": js_expr,
                    "awaitPromise": True,
                    "returnByValue": True,
                },
                session_id=target_sid,
            )
            val = res.get("result", {}).get("value")
            if isinstance(val, dict):
                return val
            return None
        except Exception:
            return None

    def close(self) -> None:
        if self.sock:
            restore_sid = getattr(self, "_restore_sid", None)
            restore_url = getattr(self, "_restore_url", None)
            if restore_sid and restore_url:
                try:
                    self._call("Page.navigate", {"url": restore_url}, session_id=restore_sid)
                except Exception:
                    pass
            try:
                self.sock.close()
            except Exception:
                pass
        self.sock = None
        self.session_id = None


def _cdp_fetch_cookies(timeout: float = 45.0) -> list[dict] | None:
    """단일 CDP 세션을 통해 네이버 로그인 쿠키 추출."""
    sess = get_cdp_session()
    if sess.cookies:
        return sess.cookies
    return None


def sync_all_chrome_profiles() -> dict[str, dict]:
    """Chrome에 열려 있는 모든 프로필(browserContextId)을 스캔하여 채널별 쿠키(.ca_cookies_<channelId>.json)를 동기화."""
    global _GLOBAL_CDP_SESSION
    if _GLOBAL_CDP_SESSION is not None:
        _GLOBAL_CDP_SESSION.close()
        _GLOBAL_CDP_SESSION = None
    sess = get_cdp_session()
    discovered = getattr(sess, "discovered_channels", {}) or {}
    sess.close()
    _GLOBAL_CDP_SESSION = None
    return discovered


def get_registered_channels() -> dict[str, dict]:
    registry_path = DATA_DIR / ".ca_channels.json"
    if registry_path.exists():
        try:
            return json.loads(registry_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def get_cookie_header(prefer_cache: bool = True, channel_id: str = CHANNEL_ID) -> str:
    """채널별 캐시된 쿠키(.ca_cookies_<channel_id>.json)가 있으면 우선 사용하고, 없거나 만료 시 Chrome 멀티 프로필에서 추출."""
    cookies: list[dict] | None = None
    ch_cookie_path = DATA_DIR / f".ca_cookies_{channel_id}.json"
    cand_paths = [ch_cookie_path]
    if channel_id == CHANNEL_ID:
        cand_paths.extend([COOKIE_LIFENKNOW_BACKUP_PATH, COOKIE_CACHE_PATH, Path("/tmp/ca_cookies.json")])
    if prefer_cache:
        for cand_path in cand_paths:
            if cand_path.exists():
                try:
                    loaded = json.loads(cand_path.read_text(encoding="utf-8"))
                    if any(c.get("name") == "NID_AUT" and c.get("value") for c in loaded):
                        cookies = loaded
                        break
                except Exception:
                    pass
    if not cookies:
        sync_all_chrome_profiles()
        if ch_cookie_path.exists():
            try:
                cookies = json.loads(ch_cookie_path.read_text(encoding="utf-8"))
            except Exception:
                cookies = None
        if not cookies and channel_id == CHANNEL_ID:
            cookies = _cdp_fetch_cookies()
    if not cookies:
        raise RuntimeError(
            f"채널 '{channel_id}'의 네이버 로그인 쿠키를 가져올 수 없습니다. "
            f"Chrome 프로필에 '{channel_id}' 소유 네이버 계정이 로그인되어 있는지 확인해 주세요."
        )
    clean_cookies = [
        c for c in cookies
        if "name" in c and "value" in c
        and c.get("domain") in (".naver.com", "naver.com")
        and c.get("name") not in ("__ca_key", "CA_KEY", "JSESSIONID")
    ]
    return "; ".join(f"{c['name']}={c['value']}" for c in clean_cookies)


class CreatorAdvisorClient:
    def __init__(
        self,
        cookie_header: str,
        human_pace: bool = True,
        delay_range: tuple[float, float] = (1.5, 3.8),
        service: str = SERVICE,
        channel_id: str = CHANNEL_ID,
    ):
        self.cookie_map: dict[str, str] = {}
        for part in cookie_header.split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                k_clean = k.strip()
                if k_clean not in ("__ca_key", "CA_KEY", "JSESSIONID"):
                    self.cookie_map[k_clean] = v.strip()
        self.orig_nid_ses: str = self.cookie_map.get("NID_SES", "")
        self.owner_user_id: str = ""
        self.human_pace: bool = human_pace
        self.delay_range: tuple[float, float] = delay_range
        self.service: str = service
        self.channel_id: str = channel_id
        self._req_count: int = 0
        self._last_section: str = ""
        self.headers = {
            "Cookie": self._build_cookie_header(),
            "User-Agent": DEFAULT_USER_AGENT,
            "Referer": f"https://creator-advisor.naver.com/{service}/{channel_id}/trends",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Dest": "empty",
        }
        self.cdp_tab: CDPTabSession | None = None

    def human_pause(self, min_s: float | None = None, max_s: float | None = None, reason: str = "") -> None:
        """사람이 화면(차트/표)을 읽고 탭을 클릭하는 것과 동일한 랜덤 지터(Jitter) 대기."""
        if not self.human_pace:
            return
        lo = min_s if min_s is not None else self.delay_range[0]
        hi = max_s if max_s is not None else self.delay_range[1]
        wait_s = random.uniform(lo, hi)
        if reason:
            print(f"[PACE] {reason} ({wait_s:.1f}초 대기)...", file=sys.stderr)
        time.sleep(wait_s)

    def _sync_referer_and_pace(self, path: str) -> None:
        section = "trends"
        if path.startswith("/integrated-analysis"):
            section = "integrated-analysis"
        elif path.startswith("/inflow-analysis"):
            section = "inflow-analysis"
        elif path.startswith("/trend"):
            section = "trends"
        self.headers["Referer"] = f"https://creator-advisor.naver.com/{self.service}/{self.channel_id}/{section}"
        if path == "/accounts/channels":
            return
        self._req_count += 1
        if self._last_section and self._last_section != section:
            self.human_pause(3.2, 6.4, reason=f"메뉴 탭 이동 ({self._last_section} -> {section})")
        elif self._req_count > 1:
            if self._req_count % 5 == 0:
                self.human_pause(3.5, 6.8, reason="데이터 표·차트 확인 휴지기")
            else:
                self.human_pause()
        self._last_section = section

    def _build_cookie_header(self) -> str:
        return "; ".join(f"{k}={v}" for k, v in self.cookie_map.items())

    @staticmethod
    def _build_url(path: str, params: dict | None = None) -> str:
        url = f"{API_BASE}{path}"
        if params:
            sorted_items = [(k, v) for k, v in sorted(params.items()) if v is not None]
            query = urllib.parse.urlencode(sorted_items, doseq=True)
            url = f"{url}?{query}"
        return url

    def _cdp_try_variations(self, path: str, params: dict | None = None) -> dict | None:
        if not self.cdp_tab or not self.cdp_tab.session_id:
            return None
        cand_param_dicts: list[dict | None] = [params]
        if params:
            if "contentType" in params or "ct" in params:
                p_no_ct = {k: v for k, v in params.items() if k not in ("contentType", "ct")}
                cand_param_dicts.append(p_no_ct)
                p_text = dict(p_no_ct)
                if "contentType" in params:
                    p_text["contentType"] = "text"
                else:
                    p_text["ct"] = "text"
                cand_param_dicts.append(p_text)
            if "limit" in params and params.get("limit") not in (10, "10"):
                p_lim10 = dict(params)
                p_lim10["limit"] = 10
                cand_param_dicts.append(p_lim10)
        seen_urls: set[str] = set()
        last_res: dict | None = None
        for p_dict in cand_param_dicts:
            u = self._build_url(path, p_dict)
            if u in seen_urls:
                continue
            seen_urls.add(u)
            res = self.cdp_tab.fetch_json(u)
            if isinstance(res, dict):
                last_res = res
                if res.get("status") != "fail" and res.get("_http_status", 200) < 400:
                    return res
        if last_res is not None:
            print(f"[DEBUG] Retry C(CDP in-tab fetch) 응답 ({path}): {str(last_res)[:250]}", file=sys.stderr)
        return None

    def _absorb_set_cookies(self, resp, ignore_nid_ses: bool = False) -> list[str]:
        set_cookies = resp.info().get_all("Set-Cookie") or []
        absorbed: list[str] = []
        for sc in set_cookies:
            first_part = sc.split(";", 1)[0].strip()
            if "=" in first_part:
                k, v = first_part.split("=", 1)
                k_clean = k.strip()
                if ignore_nid_ses and k_clean == "NID_SES":
                    continue
                self.cookie_map[k_clean] = v.strip()
                absorbed.append(k_clean)
        if absorbed:
            self.headers["Cookie"] = self._build_cookie_header()
        return absorbed

    def init_channel_session(self, service: str = SERVICE, channel_id: str = CHANNEL_ID) -> dict:
        """채널별 상세 분석 API 호출 전 /accounts/channels를 호출하여 __ca_key 세션 쿠키를 신규 발급받음."""
        self.service = service
        self.channel_id = channel_id
        self.headers["Referer"] = f"https://creator-advisor.naver.com/{service}/{channel_id}/inflow-analysis"
        self.cookie_map.pop("__ca_key", None)
        self.cookie_map.pop("CA_KEY", None)
        if self.orig_nid_ses:
            self.cookie_map["NID_SES"] = self.orig_nid_ses
        self.headers["Cookie"] = self._build_cookie_header()

        url = f"{API_BASE}/accounts/channels"
        req = urllib.request.Request(url, headers=self._build_ca_sig_headers("/accounts/channels"))
        with urllib.request.urlopen(req, timeout=15) as resp:
            absorbed = self._absorb_set_cookies(resp, ignore_nid_ses=False)
            data = json.loads(resp.read().decode("utf-8"))
        for item in data.get("data") or []:
            if isinstance(item, dict) and item.get("channelId") == channel_id:
                self.owner_user_id = item.get("channelOwnerId") or item.get("userId") or ""
        print(
            f"[INFO] /accounts/channels 응답 Set-Cookie={absorbed}, owner_user_id={self.owner_user_id}",
            file=sys.stderr,
        )
        return data

    def _build_ca_sig_headers(self, path: str, method: str = "GET") -> dict[str, str]:
        hdrs = dict(self.headers)
        raw_ca = urllib.parse.unquote(self.cookie_map.get("__ca_key", ""))
        key_n = raw_ca.split(".", 1)[0] if raw_ca else ""
        if key_n:
            pathname = f"/api/v6{path}" if not path.startswith("/api/v6") else path
            nonce = str(uuid.uuid4())
            ts = str(int(time.time() * 1000))
            msg = f"{method.upper()}|{pathname}|{ts}|{nonce}"
            sig = hmac.new(key_n.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).hexdigest()
            hdrs["X-CA-Nonce"] = nonce
            hdrs["X-CA-Ts"] = ts
            hdrs["X-CA-Sig"] = sig
            hdrs["instanceId"] = ""
        return hdrs

    def get(self, path: str, params: dict | None = None) -> dict:
        if path != "/accounts/channels" and "__ca_key" not in self.cookie_map:
            try:
                self.init_channel_session(service=self.service, channel_id=self.channel_id)
            except Exception:
                pass
        self._sync_referer_and_pace(path)
        url = self._build_url(path, params)
        req = urllib.request.Request(url, headers=self._build_ca_sig_headers(path))
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                self._absorb_set_cookies(resp)
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="ignore")
            except Exception:
                pass
            if e.code == 403 and path != "/accounts/channels":
                print(f"[DEBUG] 1차 호출 403 ({path}): {err_body[:200]}", file=sys.stderr)
                try:
                    self.init_channel_session()
                    req_retry = urllib.request.Request(url, headers=self._build_ca_sig_headers(path))
                    with urllib.request.urlopen(req_retry, timeout=15) as resp_retry:
                        self._absorb_set_cookies(resp_retry)
                        return json.loads(resp_retry.read().decode("utf-8"))
                except urllib.error.HTTPError as er:
                    try:
                        b_r = er.read().decode("utf-8", errors="ignore")
                    except Exception:
                        b_r = ""
                    print(f"[DEBUG] 재발급 후 403 ({path}): {b_r[:200]}", file=sys.stderr)
            raise RuntimeError(f"HTTP Error {e.code}: {e.reason} {err_body}") from e


def format_rank_change(rc: int | None) -> str:
    if rc is None:
        return "new"
    if rc == 0:
        return "-"
    if rc > 0:
        return f"+{rc}"
    return str(rc)


def format_query_list(query_list: list[dict]) -> str:
    items = []
    for idx, item in enumerate(query_list, 1):
        rank = item.get("rank") or idx
        q = item.get("query", "").strip()
        rc = format_rank_change(item.get("rankChange"))
        items.append(f"{rank}. {q} ({rc})")
    return " | ".join(items)


def format_duration_sec(ms: float | int) -> tuple[float, str]:
    sec = round(ms / 1000.0, 1)
    total_sec_int = int(round(ms / 1000.0))
    m, s = divmod(total_sec_int, 60)
    if m > 0:
        return sec, f"{sec:.1f}초 ({m}분 {s}초)"
    return sec, f"{sec:.1f}초"


def parse_demo_code(code: str) -> str:
    parts = code.split("_")
    if len(parts) != 2:
        return code
    g_code, a_code = parts[0], parts[1]
    g_label = GENDER_LABELS.get(g_code, g_code)
    a_label = AGE_LABELS.get(a_code, a_code)
    if not g_label and not a_label:
        return "전체"
    return f"{a_label} {g_label}".strip()


def resolve_target_date(client: CreatorAdvisorClient, requested_date: str | None) -> str:
    """요청된 날짜가 있으면 사용하고, 없으면 어제(D-1)부터 최근 유효 기준일을 탐색."""
    if requested_date:
        d = requested_date.replace(".", "").replace("-", "").strip()
        if len(d) == 8:
            return f"{d[:4]}-{d[4:6]}-{d[6:8]}"
        return requested_date

    today = datetime.date.today()
    for offset in range(1, 5):
        cand = (today - datetime.timedelta(days=offset)).strftime("%Y-%m-%d")
        try:
            res = client.get(
                "/trend/category-inflow-ranks",
                {"service": SERVICE, "contentType": "text", "interval": "day", "date": cand},
            )
            if res.get("data"):
                return cand
        except Exception:
            continue
    return (today - datetime.timedelta(days=1)).strftime("%Y-%m-%d")


def summarize_timeseries(metric_list: list[dict]) -> str:
    """15일치 일별 지수에서 시작일, 주요 변곡점(최고/최저/급등락), 최근일을 간결하게 화살표로 요약."""
    if not metric_list:
        return "데이터 없음"
    n = len(metric_list)
    if n <= 6:
        selected_indices = list(range(n))
    else:
        vals = [m.get("metricValue", 0) or 0 for m in metric_list]
        max_val = max(vals)
        min_val = min(vals)
        key_set = {0, n - 1, n - 2}
        for i, v in enumerate(vals):
            if v == max_val or v == min_val:
                key_set.add(i)
        # 여전히 6개 미만이면 중간 지점 보강
        for step_idx in [n // 3, (2 * n) // 3]:
            if len(key_set) < 6:
                key_set.add(step_idx)
        selected_indices = sorted(key_set)
        # 너무 많으면 최대 7개로 압축 (시작, 최고점들, 최저점, 마지막-1, 마지막 우선)
        if len(selected_indices) > 7:
            must_keep = {0, n - 2, n - 1}
            for i, v in enumerate(vals):
                if v == max_val:
                    must_keep.add(i)
            for i in selected_indices:
                if len(must_keep) < 6:
                    must_keep.add(i)
            selected_indices = sorted(must_keep)

    parts = []
    for i in selected_indices:
        item = metric_list[i]
        d_str = item.get("date", "")
        mm_dd = f"{d_str[5:7]}/{d_str[8:10]}" if len(d_str) >= 10 else d_str
        val = item.get("metricValue", 0)
        if val == 100 or i == n - 1:
            parts.append(f"{mm_dd}(**{val}**)")
        else:
            parts.append(f"{mm_dd}({val})")
    return " → ".join(parts)


def collect_trends_markdown(
    target_date: str | None = None,
    top_demo_count: int = 9,
    human_pace: bool = True,
    delay_range: tuple[float, float] = (1.5, 3.8),
) -> tuple[str, Path, str]:
    cookie_header = get_cookie_header()
    client = CreatorAdvisorClient(cookie_header, human_pace=human_pace, delay_range=delay_range)

    date_str = resolve_target_date(client, target_date)  # YYYY-MM-DD
    dt_obj = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
    date_dot = dt_obj.strftime("%Y. %m. %d.")
    date_compact = dt_obj.strftime("%Y%m%d")
    collected_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M KST")

    # 0. 선호 카테고리 조회 (앞 8개를 채널 설정 관심 카테고리로 사용)
    pref_res = client.get(f"/accounts/preferred-category/{SERVICE}", {"contentType": "text"})
    pref_cats = pref_res.get("category") or []
    interest_cats = pref_cats[:8] if len(pref_cats) >= 8 else DEFAULT_INTEREST_CATEGORIES

    # 1. 전체 카테고리 유입순 순위 (32개)
    inflow_ranks_res = client.get(
        "/trend/category-inflow-ranks",
        {"service": SERVICE, "contentType": "text", "interval": "day", "date": date_str},
    )
    inflow_cats: list[str] = inflow_ranks_res.get("data") or []
    if not inflow_cats:
        raise RuntimeError(
            f"기준일 {date_str} 데이터는 아직 네이버 크리에이터 어드바이저 일간 집계가 완료되지 않았습니다. (매일 오전 7~9시경 집계 완료)"
        )
    inflow_rank_map = {cat: idx + 1 for idx, cat in enumerate(inflow_cats)}

    # 32개 카테고리 인기유입검색어 조회 (3개씩 배치 호출)
    all_cats_to_fetch = list(dict.fromkeys(interest_cats + inflow_cats))
    cat_queries_map: dict[str, list[dict]] = {}
    for i in range(0, len(all_cats_to_fetch), 3):
        batch = all_cats_to_fetch[i : i + 3]
        res = client.get(
            "/trend/category",
            {
                "service": SERVICE,
                "categories": ",".join(batch),
                "contentType": "text",
                "interval": "day",
                "date": date_str,
                "hasRankChange": "true",
                "limit": 20,
            },
        )
        for entry in res.get("data") or []:
            cat_queries_map[entry["category"]] = entry.get("queryList") or []

    # 2. 성별·연령별 인기유입검색어
    demo_ranks_res = client.get(
        "/trend/demo-inflow-ranks",
        {"service": SERVICE, "contentType": "text", "interval": "day", "metric": "cv", "date": date_str},
    )
    demo_ranks: list[str] = demo_ranks_res.get("data") or []
    demo_queries_map: dict[str, list[dict]] = {}
    for code in demo_ranks[:top_demo_count]:
        parts = code.split("_")
        g_code = parts[0] if len(parts) == 2 else ""
        a_code = parts[1] if len(parts) == 2 else ""
        res = client.get(
            "/trend/demo",
            {
                "service": SERVICE,
                "contentType": "text",
                "interval": "day",
                "metric": "cv",
                "date": date_str,
                "age": "" if a_code == "all" else a_code,
                "gender": g_code if g_code in ("f", "m") else "",
                "hasRankChange": "true",
                "limit": 20,
            },
        )
        for entry in res.get("data") or []:
            demo_queries_map[code] = entry.get("queryList") or []

    # 3. 메인 유입 트렌드 (도메인 비중 & 인기 콘텐츠 Top 20)
    ref_dom_res = client.get(
        "/trend/main-inflow-referrer-domain",
        {"service": SERVICE, "interval": "day", "date": date_str},
    )
    ref_domains = ref_dom_res.get("data") or []

    main_cont_res = client.get(
        "/trend/main-inflow-content-ranks",
        {"service": SERVICE, "interval": "day", "date": date_str},
    )
    main_contents = main_cont_res.get("data") or []

    # 4. 주제별 비교 (전체 32개 카테고리 조회수 지수 및 평균 체류시간)
    comp_res = client.get(
        "/trend/category-comparison",
        {"service": SERVICE, "interval": "day", "date": date_str},
    )
    comp_groups = comp_res.get("data") or []
    comp_rows = []
    for grp in comp_groups:
        grp_name = grp.get("name", "")
        for cat_item in grp.get("categories") or []:
            comp_rows.append({
                "group": grp_name,
                "category": cat_item.get("name", ""),
                "cv_index": int(round(cat_item.get("metricValue", 0) or 0)),
                "duration_ms": cat_item.get("averageDuration", 0) or 0,
            })
    # 체류시간 순위 계산 (1위, 2위 표기용)
    by_duration = sorted(comp_rows, key=lambda r: r["duration_ms"], reverse=True)
    duration_rank_map = {r["category"]: idx + 1 for idx, r in enumerate(by_duration)}
    # 조회지수 내림차순, 같으면 유입순 정렬
    comp_rows.sort(key=lambda r: (-r["cv_index"], inflow_rank_map.get(r["category"], 999)))

    # 5. 관심 설정 8개 카테고리 일별 조회수 추이 (최근 15일: D-14 ~ D)
    start_dt = dt_obj - datetime.timedelta(days=14)
    start_date_str = start_dt.strftime("%Y-%m-%d")
    ts_map: dict[str, list[dict]] = {}
    for cat in interest_cats:
        res = client.get(
            "/trend/category-view-count",
            {
                "service": SERVICE,
                "interval": "day",
                "startDate": start_date_str,
                "endDate": date_str,
                "categories": cat,
            },
        )
        data_list = res.get("data") or []
        if data_list:
            ts_map[cat] = data_list[0].get("metricList") or []

    # ── 마크다운 리포트 생성 ──
    lines: list[str] = []
    lines.append(f"# 네이버 크리에이터 어드바이저 트렌드 리포트 (`{CHANNEL_ID}` / {CHANNEL_NAME})")
    lines.append("")
    lines.append(f"- **수집 URL**: {TRENDS_URL}")
    lines.append(f"- **기준일**: `{date_dot}` (일간 기준)")
    lines.append(f"- **수집 시각**: `{collected_at}`")
    interest_formatted = ", ".join(f"`{c}`" for c in interest_cats)
    lines.append(f"- **채널 설정 관심 카테고리 ({len(interest_cats)}개)**: {interest_formatted}")
    lines.append(f"- **전체 카테고리 유입순 순위 ({len(inflow_cats)}개)**:")
    inflow_ranking_str = " > ".join(f"{idx + 1}. {c}" for idx, c in enumerate(inflow_cats))
    lines.append(f"  {inflow_ranking_str}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"## 1. [검색 유입 트렌드] 주제별 인기유입검색어 (전체 {len(inflow_cats)}개 카테고리별 Top 20)")
    lines.append("")
    lines.append("> 표기: `순위. 검색어 (순위변동)` — `new`는 신규 진입, `-`는 변동 없음(0), `+숫자`는 상승, `-숫자`는 하락")
    lines.append("")
    lines.append(f"### ① 채널 설정 관심 카테고리 ({len(interest_cats)}개)")
    lines.append("")

    for idx, cat in enumerate(interest_cats, 1):
        overall_rank = inflow_rank_map.get(cat, "-")
        lines.append(f"{idx}. **{cat} (전체 유입 {overall_rank}위)**")
        q_str = format_query_list(cat_queries_map.get(cat, []))
        lines.append(f"   {q_str}")
        lines.append("")

    other_cats = [c for c in inflow_cats if c not in interest_cats]
    lines.append(f"### ② 기타 전체 카테고리 ({len(other_cats)}개)")
    lines.append("")
    for cat in other_cats:
        overall_rank = inflow_rank_map.get(cat, "-")
        q_str = format_query_list(cat_queries_map.get(cat, []))
        lines.append(f"- **{cat} ({overall_rank}위)**: {q_str}")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 2. [검색 유입 트렌드] 성별·연령별 인기유입검색어")
    lines.append("")
    lines.append(f"- **유입순 성별·연령 그룹 순위 ({len(demo_ranks)}개)**:")
    demo_ranking_str = " > ".join(f"{idx + 1}. {parse_demo_code(code)}" for idx, code in enumerate(demo_ranks))
    lines.append(f"  {demo_ranking_str}")
    lines.append("")
    for idx, code in enumerate(demo_ranks[:top_demo_count], 1):
        label = parse_demo_code(code)
        q_str = format_query_list(demo_queries_map.get(code, []))
        lines.append(f"- **{label} ({idx}위)**: {q_str}")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 3. [메인 유입 트렌드] 유입 경로 및 인기 콘텐츠 Top 20")
    lines.append("")
    lines.append("### ① 네이버 메인 유입 도메인 비중 Top 5")
    for idx, dom in enumerate(ref_domains[:5], 1):
        name = dom.get("referrerDomain", "")
        ratio_pct = (dom.get("ratio", 0.0) or 0.0) * 100.0
        lines.append(f"{idx}. **{name}**: `{ratio_pct:.2f}%`")

    lines.append("")
    lines.append("### ② 네이버 메인 유입 인기 블로그 게시글 Top 20")
    for idx, item in enumerate(main_contents[:20], 1):
        title = (item.get("title") or "").replace("`", "'").strip()
        raw_url = item.get("url") or ""
        short_url = raw_url.replace("https://", "").replace("http://", "")
        lines.append(f"{idx}. `{title}` (`{short_url}`)")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(f"## 4. [주제별 비교] 전체 {len(comp_rows)}개 카테고리 조회수 지수(최대=100) 및 평균 체류시간")
    lines.append("")
    lines.append("| 대분류 | 카테고리 | 조회지수 (최대 100) | 평균 체류시간 |")
    lines.append("|---|---|---:|---|")
    for row in comp_rows:
        cat = row["category"]
        _, dur_str = format_duration_sec(row["duration_ms"])
        d_rank = duration_rank_map.get(cat, 999)
        if d_rank in (1, 2):
            dur_str = dur_str[:-1] + f" - 체류 {d_rank}위)"
        lines.append(f"| {row['group']} | {cat} | {row['cv_index']} | {dur_str} |")

    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append(
        f"## 5. [주제별 트렌드] 관심 설정 {len(interest_cats)}개 카테고리 일별 조회수 추이 ({start_date_str} ~ {date_str})"
    )
    lines.append("")
    for cat in interest_cats:
        summary_str = summarize_timeseries(ts_map.get(cat, []))
        lines.append(f"- **{cat}**: {summary_str}")

    markdown_text = "\n".join(lines) + "\n"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_path = DATA_DIR / f"creator_advisor_trends_{date_compact}.md"
    out_path.write_text(markdown_text, encoding="utf-8")

    json_payload = {
        "channel_id": CHANNEL_ID,
        "channel_name": CHANNEL_NAME,
        "service": SERVICE,
        "target_date": date_str,
        "collected_at": collected_at,
        "interest_categories": interest_cats,
        "category_inflow_ranks": inflow_cats,
        "category_queries": cat_queries_map,
        "demo_inflow_ranks": demo_ranks,
        "demo_queries": {
            code: {
                "label": parse_demo_code(code),
                "queries": demo_queries_map.get(code, []),
            }
            for code in demo_ranks[:top_demo_count]
        },
        "main_inflow_referrer_domains": ref_domains,
        "main_inflow_contents": main_contents,
        "category_comparison": comp_rows,
        "interest_category_timeseries": ts_map,
    }
    json_out_path = DATA_DIR / f"creator_advisor_trends_{date_compact}.json"
    json_out_path.write_text(json.dumps(json_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    return markdown_text, out_path, date_str


def notify_macos(title: str, message: str) -> None:
    try:
        script = f'display notification {json.dumps(message)} with title {json.dumps(title)} sound name "Glass"'
        subprocess.run(["osascript", "-e", script], check=False, capture_output=True)
    except Exception:
        pass


def find_missing_trend_dates(max_lookback_days: int = 7) -> list[str]:
    """최근 max_lookback_days 일(어제 D-1 기준) 중 아직 수집되지 않은 날짜(YYYY-MM-DD) 목록을 반환."""
    today = datetime.date.today()
    missing: list[str] = []
    for offset in range(max_lookback_days, 0, -1):
        d_obj = today - datetime.timedelta(days=offset)
        d_compact = d_obj.strftime("%Y%m%d")
        md_file = DATA_DIR / f"creator_advisor_trends_{d_compact}.md"
        json_file = DATA_DIR / f"creator_advisor_trends_{d_compact}.json"
        if not (md_file.exists() and json_file.exists()):
            missing.append(d_obj.strftime("%Y-%m-%d"))
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description="네이버 크리에이터 어드바이저 트렌드 수집기 (Human Pacing 기본 적용)")
    parser.add_argument(
        "--date",
        help="수집할 기준일 (YYYY-MM-DD 또는 YYYYMMDD). 생략 시 최신 일간 데이터(보통 어제) 자동 선택",
        default=None,
    )
    parser.add_argument(
        "--backfill",
        action="store_true",
        help="최근 누락된 날짜들을 자동으로 찾아서 순차 수집 (기본 최근 7일)",
    )
    parser.add_argument(
        "--backfill-days",
        type=int,
        default=7,
        help="--backfill 시 확인할 최근 일수 (기본 7일)",
    )
    parser.add_argument(
        "--notify",
        action="store_true",
        help="수집 완료/실패 시 macOS 시스템 알림 표시",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Human Pacing(사람 속도의 랜덤 대기)을 끄고 빠르게 수집 (기본값: 켜짐)",
    )
    parser.add_argument("--delay-min", type=float, default=1.5, help="요청 간 최소 대기 시간(초, 기본 1.5)")
    parser.add_argument("--delay-max", type=float, default=3.8, help="요청 간 최대 대기 시간(초, 기본 3.8)")
    args = parser.parse_args()

    try:
        if args.date:
            date_list: list[str | None] = [d.strip() for d in args.date.split(",") if d.strip()]
        elif args.backfill:
            missing_dates = find_missing_trend_dates(max_lookback_days=args.backfill_days)
            date_list = missing_dates if missing_dates else [None]
        else:
            date_list = [None]
        for idx, d_item in enumerate(date_list):
            if idx > 0 and not args.fast:
                wait_d = random.uniform(5.0, 10.0)
                print(f"[PACE] 다음 날짜 조회 전 {wait_d:.1f}초 대기...", file=sys.stderr)
                time.sleep(wait_d)
            try:
                _, out_path, date_str = collect_trends_markdown(
                    target_date=d_item,
                    human_pace=not args.fast,
                    delay_range=(args.delay_min, args.delay_max),
                )
                msg = f"기준일 {date_str} 트렌드 리포트 저장 완료: {out_path.name}"
                print(f"[SUCCESS] {msg}")
                print(f"[FILE] {out_path}")
                if args.notify and idx == len(date_list) - 1:
                    notify_macos("크리에이터 어드바이저 트렌드 수집 완료", msg)
            except Exception as sub_e:
                if args.backfill and len(date_list) > 1:
                    print(f"[WARN] 기준일 {d_item} 수집 건너뜀 (미집계 등): {sub_e}", file=sys.stderr)
                    continue
                raise
        return 0
    except Exception as e:
        err_msg = f"트렌드 수집 실패: {e}"
        print(f"[ERROR] {err_msg}", file=sys.stderr)
        if args.notify:
            notify_macos("크리에이터 어드바이저 트렌드 수집 오류", str(e))
        return 1


if __name__ == "__main__":
    sys.exit(main())
