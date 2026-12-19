"""Start the FlowCalendar web client with on-demand ACPs services."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def service(command, host, port, env):
    try:
        with socket.create_connection((host, port), timeout=0.4):
            raise RuntimeError(f"{host}:{port} 已占用，请关闭占用此端口的服务后重试。")
    except OSError:
        pass
    process = subprocess.Popen(command, cwd=ROOT, env=env, stdin=subprocess.PIPE if command[0] == sys.executable else None)
    try:
        deadline = time.monotonic() + 45
        while process.poll() is None:
            try:
                with socket.create_connection((host, port), timeout=0.5):
                    break
            except OSError:
                if time.monotonic() > deadline:
                    raise RuntimeError(f"{host}:{port} 启动超时")
                time.sleep(0.2)
        if process.poll() is not None:
            raise RuntimeError(f"{command[0]} 启动失败")
        yield process
    finally:
        if process.poll() is None:
            if command[0] == sys.executable:
                process.stdin.close()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    pass
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)


@contextmanager
def stack(live=True):
    port = int(os.getenv("FLOW_API_PORT", "5000"))
    web_port = int(os.getenv("FLOW_WEB_PORT", "5173"))
    env = dict(os.environ, FLOWCALENDAR_WEB="1", VITE_FLOW_API=f"http://127.0.0.1:{port}",
               FLOW_INTERNSHIP_DEMO="0" if live else "1", PYTHONUTF8="1")
    if not live:
        env.setdefault("FLOWCALENDAR_DATA_DIR", str(ROOT / ".data" / "demo"))
    backend = [sys.executable, "src/backend/desktop.py"]
    web = ["node", "node_modules/vite/bin/vite.js", "--host", "localhost",
           "--port", str(web_port), "--strictPort"]
    with service(backend, "127.0.0.1", port, env) as api, service(web, "localhost", web_port, env) as ui:
        print("真实检索" if live else "演示模式 · 虚构笔记与模拟模型", f"http://localhost:{web_port}", flush=True)
        yield api, ui


def main():
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--demo", action="store_true", help="使用模拟数据和独立数据库")
    modes.add_argument("--live", action="store_true", help="真实检索（默认）")
    args = parser.parse_args()
    try:
        with stack(not args.demo) as (api, ui):
            while api.poll() is None and ui.poll() is None:
                time.sleep(1)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
