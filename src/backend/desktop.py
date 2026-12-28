"""Serve the packaged renderer and Flask API on one private loopback port."""
import os
from pathlib import Path
import sys
from threading import Thread


def main():
    from flask import send_from_directory
    from werkzeug.serving import make_server
    from app import app, initialize_database
    from internship_runtime import runtime

    if os.getenv("FLOW_WEB_DIST"):
        install_renderer(app, send_from_directory)
    initialize_database()
    port = 0 if os.getenv("FLOW_WEB_DIST") else int(os.getenv("FLOW_API_PORT", "5000"))
    with make_server("127.0.0.1", port, app, threaded=True) as server:
        def monitor():
            # A pending synchronous read on a Windows pipe can block a
            # spawned worker while it initializes its inherited stdio.
            if os.name == "nt":
                import ctypes
                import msvcrt
                import time
                pipe = ctypes.c_void_p(msvcrt.get_osfhandle(sys.stdin.fileno()))
                while ctypes.windll.kernel32.PeekNamedPipe(pipe, None, 0, None, None, None):
                    time.sleep(0.3)
            else:
                sys.stdin.readline()
            server.shutdown()

        Thread(target=monitor, daemon=True).start()
        print(f"FLOW_READY http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        finally:
            runtime.stop()


def install_renderer(app, send_from_directory):
    root = Path(os.environ["FLOW_WEB_DIST"]).resolve(strict=True)

    @app.get("/")
    @app.get("/<path:resource>")
    def renderer(resource="index.html"):
        if "." not in resource and not resource.startswith("api/"):
            resource = "index.html"
        return send_from_directory(root, resource)


if __name__ == "__main__":
    main()
