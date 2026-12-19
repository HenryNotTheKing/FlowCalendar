"""Lazy local ACPs directory and partner. Browser links stay outside ACPs."""

import atexit
from contextlib import ExitStack
from multiprocessing import get_context
import os
from pathlib import Path
import socket
import ssl
from tempfile import TemporaryDirectory
from threading import Lock, Thread
import time


def enabled():
    from flaskAPI import _read_llm_config_file
    return _read_llm_config_file().get("internships_enabled", True) is True


def demo():
    return os.getenv("FLOW_INTERNSHIP_DEMO") == "1"


def _directory(folder, port):
    from internship_catcher.acps import directory
    from internship_catcher.acps.identity import DIRECTORY, serve
    serve(directory.application(), folder, DIRECTORY, port)


def _watch_parent():
    from multiprocessing import parent_process
    parent_process().join()
    os._exit(0)


def _worker(target, args):
    Thread(target=_watch_parent, daemon=True).start()
    target(*args)


def _partner(folder, port, directory_port, pipe, provider):
    from internship_catcher import InternshipClient, Settings
    from internship_catcher.acps import partner
    from internship_catcher.acps.identity import PARTNER, serve

    if demo():
        from internship_demo import DemoModel, DemoSource
        client = InternshipClient(Settings(), source=DemoSource(), llm=DemoModel())
    else:
        from note_links import linked_client, handle_browser_requests
        os.environ["CATCHER_INCLUDE_IMAGES"] = "false"
        if provider.get("api_key"):
            os.environ["DEEPSEEK_API_KEY"] = provider["api_key"]
            os.environ["DEEPSEEK_BASE_URL"] = provider.get("base_url") or "https://api.deepseek.com"
        client = linked_client()
        Thread(target=handle_browser_requests, args=(pipe, client), daemon=True).start()
    serve(partner.application(folder, directory_port, port, client), folder, PARTNER, port)


def _stop(process):
    if process.is_alive():
        process.terminate()
    process.join(5)
    process.close()


class LocalAgents:
    def __init__(self):
        self.lock = Lock()
        self.resources = ExitStack()
        self.workers = []

    def stop(self):
        with self.lock:
            self.resources.close()
            self.workers.clear()

    def _start(self, target, *args):
        from internship_catcher.acps.identity import HOST, LEADER, tls
        with socket.socket() as sock:
            sock.bind((HOST, 0))
            port = sock.getsockname()[1]
        process = get_context("spawn").Process(
            target=_worker, args=(target, (self.folder, port, *args)), daemon=True)
        process.start()
        self.resources.callback(_stop, process)
        self.workers.append(process)
        context = tls(self.folder, LEADER)
        deadline = time.monotonic() + 45
        while process.is_alive() and time.monotonic() < deadline:
            try:
                with socket.create_connection((HOST, port), timeout=0.5) as conn:
                    with context.wrap_socket(conn, server_hostname=HOST):
                        return port
            except (ConnectionRefusedError, TimeoutError, ssl.SSLError):
                time.sleep(0.1)
        raise RuntimeError("ACPs service unavailable")

    def _ensure(self):
        if not enabled():
            raise RuntimeError("Disabled")
        if self.workers and all(worker.is_alive() for worker in self.workers):
            return
        from flaskAPI import _read_llm_config_file
        from internship_catcher.acps.identity import issue_credentials
        self.resources.close()
        self.workers.clear()
        try:
            self.folder = Path(self.resources.enter_context(TemporaryDirectory())) / "certs"
            issue_credentials(self.folder)
            self.port = self._start(_directory)
            self.pipe, child = get_context("spawn").Pipe()
            self.resources.callback(self.pipe.close)
            with child:
                self._start(_partner, self.port, child, _read_llm_config_file().get("deepseek") or {})
        except BaseException:
            self.resources.close()
            self.workers.clear()
            raise

    def endpoint(self):
        with self.lock:
            self._ensure()
            return self.folder, self.port

    def browser(self, action, *args):
        if demo():
            raise RuntimeError("Demo")
        with self.lock:
            self._ensure()
            self.pipe.send((action, args))
            if not self.pipe.poll(120):
                self.resources.close()
                self.workers.clear()
                raise TimeoutError()
            result, error = self.pipe.recv()
            if error:
                raise RuntimeError(error)
            return result


runtime = LocalAgents()
atexit.register(runtime.stop)
