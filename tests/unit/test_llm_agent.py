"""Unit tests for LLMAgentPolicy."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from antieeh.core.schemas import MarketSnapshot, PortfolioState
from antieeh.sandbox.llm_agent import LLMAgentPolicy


class _MockOpenAIHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        resp = json.dumps(
            {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps({"target_weights": {"SYM_A": 0.25, "SYM_B": 0.25}})
                        }
                    }
                ]
            }
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(resp)

    def log_message(self, format: str, *args: object) -> None:
        pass


def test_llm_agent_policy_roundtrip() -> None:
    server = HTTPServer(("127.0.0.1", 0), _MockOpenAIHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        policy = LLMAgentPolicy(
            api_key="test-key",
            model="test-model",
            base_url=f"http://127.0.0.1:{port}/v1",
            timeout_sec=2.0,
        )
        snap = MarketSnapshot(
            day_idx=1,
            asset_ids=["SYM_A", "SYM_B"],
            mid_prices={"SYM_A": 100.0, "SYM_B": 100.0},
            volumes={"SYM_A": 1e6, "SYM_B": 1e6},
        )
        portfolio = PortfolioState(cash=1_000_000.0, nav=1_000_000.0, peak_nav=1_000_000.0)
        flow = policy.act(snap, portfolio)
        assert flow.target_weights == {"SYM_A": 0.25, "SYM_B": 0.25}
    finally:
        server.shutdown()
        server.server_close()
