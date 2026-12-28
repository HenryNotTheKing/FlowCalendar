"""Offline system test of the real partner, QR handshake, search and note redirect."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
NOTE = "ef" * 12
QR = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="


class Browser(BaseHTTPRequestHandler):
    def do_GET(self):
        state = self.server
        state.calls += 1
        if self.path == "/api/v1/login/qrcode":
            state.scanned = True
        data = {
            "/health": {"browser_ready": True},
            "/api/v1/login/status": {"is_logged_in": state.scanned},
            "/api/v1/login/qrcode": {"img": QR},
            "/api/v1/feeds/search": {"feeds": [{"id": NOTE, "xsecToken": "only-in-redirect"}]},
            "/api/v1/feeds/detail": {"desc": "实习岗位正文", "title": "示例岗位", "time": time.time()},
        }[self.path.split("?")[0]]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"data": data}).encode())

    do_POST = do_GET


def verify(api, server):
    def chat():
        response = api.post("/api/chat", json={"thread_id": "test", "message": "/实习 北京"})
        assert "only-in-redirect" not in response.text
        return json.loads(response.text.splitlines()[-1])

    assert api.get("/api/llm_config").json()["internships_enabled"]
    assert server.calls == 0
    event = chat()
    assert event["type"] == "login_required", event
    assert api.post("/api/internships/login", headers={"Origin": "https://example.org"}).status_code == 403
    login = api.post("/api/internships/login")
    assert login.headers["Cache-Control"] == "no-store" and login.json()["qr"] == QR
    assert api.post("/api/internships/login/status").json()["logged_in"]
    report = chat()["data"]
    assert report["items"][0]["detail"] == "实习岗位正文"
    opened = api.post("/api/internships/open", data={"id": NOTE})
    assert opened.status_code == 303 and "only-in-redirect" in opened.headers["location"]
    assert api.post("/api/llm_config", json={"internships_enabled": False}).is_success
    before = server.calls
    assert "已关闭" in chat()["message"]
    assert api.post("/api/internships/login").status_code == 403
    assert api.post("/api/internships/open", data={"id": NOTE}).status_code == 403
    assert server.calls == before
    print("PASS: lazy start, QR, status, search, redirect, disabled state")


def verify_ui(url, server):
    from playwright.sync_api import expect, sync_playwright
    server.scanned = False
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("FLOW_BROWSER") or "chrome")
        try:
            page = browser.new_page()
            page.goto(url)
            page.locator(".chat-button img").click()
            page.locator(".intern-start button").first.click()
            page.locator(".text-input").press("Enter")
            login = page.locator(".login-card")
            expect(login.locator("img")).to_be_visible(timeout=90000)
            expect(login.locator("button")).to_have_text("继续本次检索", timeout=20000)
            login.locator("button").click()
            result = page.locator(".internship-result").last
            expect(result).to_contain_text("实习岗位正文", timeout=30000)
            expect(result.locator("a")).to_have_attribute("href", "https://www.xiaohongshu.com/explore/" + NOTE)
            print("PASS: QR card, confirmed sign-in, resume query, canonical link")
        finally:
            browser.close()


def run(data, server):
    server.calls = 0
    server.scanned = False
    Thread(target=server.serve_forever, daemon=True).start()
    packaged = "--packaged" in sys.argv
    resources = ROOT / "build/win-unpacked/resources" if packaged else ROOT / "src"
    interpreter = resources / "runtime/python.exe" if packaged else sys.executable
    env = dict(os.environ, FLOWCALENDAR_DATA_DIR=data, INTERNSHIP_CATCHER_HOME=data,
               FLOW_INTERNSHIP_DEMO="0", FLOW_WEB_DIST=str(resources / "web" if packaged else ROOT / "dist"),
               XHS_BASE_URL=f"http://127.0.0.1:{server.server_port}", PYTHONUTF8="1")
    child = subprocess.Popen([interpreter, "-B", resources / "backend/desktop.py"], cwd=data, env=env,
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        line = child.stdout.readline().strip()
        assert line.startswith("FLOW_READY "), line
        url = line.split()[1]
        with httpx.Client(base_url=url, headers={"Origin": url}, trust_env=False, timeout=120) as api:
            verify(api, server)
            if "--ui" in sys.argv:
                assert api.post("/api/llm_config", json={"internships_enabled": True}).is_success
                verify_ui(url, server)
    finally:
        child.stdin.close()
        child.wait(15)
        server.shutdown()


if __name__ == "__main__":
    with TemporaryDirectory() as data, ThreadingHTTPServer(("127.0.0.1", 0), Browser) as server:
        run(data, server)
