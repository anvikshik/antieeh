"""Unit tests for the minimal Web UI & /api/run endpoint."""

import json
import threading
import urllib.request
from http.server import HTTPServer

from antieeh.api.web import AntiEEHHandler


def test_web_ui_and_api_run() -> None:
    server = HTTPServer(("127.0.0.1", 0), AntiEEHHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        # 1. GET / returns HTML
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2.0) as resp:
            html = resp.read().decode("utf-8")
            assert "AntiEEH" in html

        # 2. POST /api/run returns report + human_summary
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/run",
            data=json.dumps({"agent": "equal_weight", "seeds": 2, "days": 15}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            assert "report" in data
            assert "human_summary" in data
            assert "AntiEEH Report Card" in data["human_summary"]
    finally:
        server.shutdown()
        server.server_close()
