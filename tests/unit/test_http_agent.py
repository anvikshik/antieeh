"""Unit tests for HttpAgentPolicy."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from antieeh.core.schemas import MarketSnapshot, PortfolioState
from antieeh.sandbox.http_agent import HttpAgentPolicy


class _MockBotHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        data = json.loads(self.rfile.read(length).decode("utf-8"))
        assets = data["snapshot"]["asset_ids"]
        resp = json.dumps({"target_weights": {a: 1.0 / len(assets) for a in assets}}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format: str, *args: object) -> None:
        pass


def test_http_agent_policy_roundtrip() -> None:
    server = HTTPServer(("127.0.0.1", 0), _MockBotHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        policy = HttpAgentPolicy(url=f"http://127.0.0.1:{port}/act", timeout_sec=2.0)
        snap = MarketSnapshot(
            day_idx=1,
            asset_ids=["SYM_A", "SYM_B"],
            mid_prices={"SYM_A": 100.0, "SYM_B": 100.0},
            volumes={"SYM_A": 1e6, "SYM_B": 1e6},
        )
        portfolio = PortfolioState(cash=1_000_000.0, nav=1_000_000.0, peak_nav=1_000_000.0)
        flow = policy.act(snap, portfolio)
        assert flow.target_weights == {"SYM_A": 0.5, "SYM_B": 0.5}
    finally:
        server.shutdown()
        server.server_close()


def test_http_agent_policy_unreachable_falls_back_to_hold() -> None:
    policy = HttpAgentPolicy(url="http://127.0.0.1:1/unreachable", timeout_sec=0.2)
    snap = MarketSnapshot(
        day_idx=1,
        asset_ids=["SYM_A"],
        mid_prices={"SYM_A": 100.0},
        volumes={"SYM_A": 1e6},
    )
    portfolio = PortfolioState(cash=1_000_000.0, nav=1_000_000.0, peak_nav=1_000_000.0)
    flow = policy.act(snap, portfolio)
    assert flow.target_weights == {}
