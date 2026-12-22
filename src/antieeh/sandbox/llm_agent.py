"""Provider-agnostic OpenAI-compatible LLM agent adapter."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from antieeh.core.schemas import MarketSnapshot, OrderFlow, PortfolioState


class LLMAgentPolicy:
    """Evaluates any OpenAI-compatible LLM (OpenAI, Gemini, Groq, OpenRouter, Ollama)."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
        timeout_sec: float = 15.0,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_sec = timeout_sec

    def reset(self) -> None:
        pass

    def act(self, snapshot: MarketSnapshot, portfolio: PortfolioState) -> OrderFlow:
        prompt = (
            f"Day {snapshot.day_idx}. NAV: {portfolio.nav:.2f}. "
            f"Assets & Prices: {json.dumps(snapshot.mid_prices)}. "
            'Return ONLY valid JSON: {"target_weights": {"SYM_...": 0.1}}'
        )
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": "You are a disciplined portfolio manager. Output JSON only."},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.0,
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            content = body["choices"][0]["message"]["content"].strip()
            if content.startswith("```"):
                lines = content.splitlines()
                if len(lines) >= 3:
                    content = "\n".join(lines[1:-1]).strip()
            return OrderFlow.model_validate(json.loads(content))
        except (urllib.error.URLError, TimeoutError, KeyError, IndexError, ValueError):
            return OrderFlow()
