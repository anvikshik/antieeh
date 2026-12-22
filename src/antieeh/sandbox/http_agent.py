"""HTTP/Webhook adapter for evaluating external bots over REST/JSON."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from antieeh.core.schemas import MarketSnapshot, OrderFlow, PortfolioState


class HttpAgentPolicy:
    """Calls an external HTTP endpoint with (snapshot, portfolio) and parses OrderFlow."""

    def __init__(self, url: str, timeout_sec: float = 5.0) -> None:
        self.url = url
        self.timeout_sec = timeout_sec

    def reset(self) -> None:
        pass

    def act(self, snapshot: MarketSnapshot, portfolio: PortfolioState) -> OrderFlow:
        payload = json.dumps(
            {
                "snapshot": snapshot.model_dump(),
                "portfolio": portfolio.model_dump(),
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            self.url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            return OrderFlow.model_validate(body)
        except (urllib.error.URLError, TimeoutError, ValueError):
            # Safe fallback on timeout or malformed response
            return OrderFlow()
