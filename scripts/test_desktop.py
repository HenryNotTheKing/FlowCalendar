"""Run the packaged app with a temporary profile and synthetic ACPs data."""
from pathlib import Path
import os
import socket
import subprocess
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
from test_internships_ui import check


def test_app(data):
    exe = Path(__file__).resolve().parents[1] / "build/win-unpacked/Flow Calendar.exe"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, FLOW_INTERNSHIP_DEMO="1", FLOWCALENDAR_DATA_DIR=data,
               INTERNSHIP_CATCHER_HOME=data)
    process = subprocess.Popen([exe, "--user-data-dir=" + data, f"--remote-debugging-port={port}"],
                               env=env)
    endpoint = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError("Desktop exited before initialization")
            try:
                with urlopen(endpoint + "/json/list", timeout=1) as response:
                    if b"http://127.0.0.1:" in response.read():
                        break
            except OSError:
                pass
            time.sleep(.5)
        else:
            raise TimeoutError("Desktop did not serve the renderer")
        with sync_playwright() as pw:
            browser = pw.chromium.connect_over_cdp(endpoint)
            page = browser.contexts[0].pages[0]
            page.wait_for_url("http://127.0.0.1:*/")
            check(page, page.url)
            page.close()
            process.wait(timeout=15)
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(10)
        time.sleep(2)


if __name__ == "__main__":
    with TemporaryDirectory() as data:
        test_app(data)
