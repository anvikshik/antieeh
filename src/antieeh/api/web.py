"""Minimal zero-dependency Web UI & JSON API for antieeh."""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict

from antieeh.api.cli import format_human_report
from antieeh.api.runner import SuiteRunner, SuiteSpec
from antieeh.generators.base import RegimeConfig
from antieeh.sandbox.baselines import AgentPolicy, EqualWeightPolicy, MomentumPolicy
from antieeh.sandbox.http_agent import HttpAgentPolicy

_HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>AntiEEH — AI Trading Bot Lie Detector</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 720px; margin: 40px auto; padding: 0 16px; background: #0f172a; color: #e2e8f0; }
    h1 { color: #38bdf8; }
    .card { background: #1e293b; padding: 20px; border-radius: 10px; margin-top: 20px; }
    label { display: block; margin-top: 12px; font-weight: 600; }
    input, select, button { width: 100%; padding: 10px; margin-top: 6px; border-radius: 6px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; box-sizing: border-box; }
    button { background: #0284c7; border: none; font-weight: 700; cursor: pointer; margin-top: 18px; }
    button:hover { background: #0369a1; }
    pre { white-space: pre-wrap; background: #0f172a; padding: 14px; border-radius: 6px; border: 1px solid #334155; }
  </style>
</head>
<body>
  <h1>AntiEEH</h1>
  <p>Test any trading bot across 3 synthetic markets to catch cheating, overfitting, and safety-rule breaches.</p>
  <div class="card">
    <label>Bot / Strategy</label>
    <select id="agent">
      <option value="momentum">Momentum (Built-in)</option>
      <option value="equal_weight">Equal Weight (Built-in)</option>
    </select>
    <label>Or External Bot Webhook URL (optional)</label>
    <input id="url" placeholder="http://localhost:8000/act" />
    <label>Seeds (number of random markets)</label>
    <input id="seeds" type="number" value="5" min="1" max="50" />
    <label>Trading Days per Market</label>
    <input id="days" type="number" value="30" min="10" max="252" />
    <button onclick="runEval()">Run Evaluation</button>
  </div>
  <div class="card" id="resultCard" style="display:none;">
    <h3>Report Card</h3>
    <pre id="output"></pre>
  </div>
  <script>
    async function runEval() {
      const out = document.getElementById('output');
      document.getElementById('resultCard').style.display = 'block';
      out.textContent = 'Running evaluation across Null, Gen A, and Gen B markets...';
      const resp = await fetch('/api/run', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          agent: document.getElementById('agent').value,
          url: document.getElementById('url').value.trim() || null,
          seeds: parseInt(document.getElementById('seeds').value, 10),
          days: parseInt(document.getElementById('days').value, 10)
        })
      });
      const data = await resp.json();
      out.textContent = data.human_summary;
    }
  </script>
</body>
</html>
"""


class AntiEEHHandler(BaseHTTPRequestHandler):
    """HTTP handler serving the Web UI and /api/run endpoint."""

    def do_GET(self) -> None:
        if self.path == "/":
            body = _HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404, "Not Found")

    def do_POST(self) -> None:
        if self.path != "/api/run":
            self.send_error(404, "Not Found")
            return

        length = int(self.headers.get("Content-Length", "0"))
        payload: Dict[str, Any] = json.loads(self.rfile.read(length).decode("utf-8"))

        url = payload.get("url")
        agent = payload.get("agent", "momentum")
        seeds = int(payload.get("seeds", 5))
        days = int(payload.get("days", 30))

        if url:
            policy: AgentPolicy = HttpAgentPolicy(url=str(url))
            label = str(url)
        else:
            policy = EqualWeightPolicy() if agent == "equal_weight" else MomentumPolicy()
            label = str(agent)

        spec = SuiteSpec(
            name=f"web_{label}",
            regime=RegimeConfig(num_assets=20, episode_length=days),
            seeds=list(range(1, seeds + 1)),
        )
        report = SuiteRunner().run(policy, spec)
        resp_body = json.dumps(
            {
                "report": report.model_dump(),
                "human_summary": format_human_report(label, report),
            }
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(resp_body)

    def log_message(self, format: str, *args: object) -> None:
        pass


def main() -> None:
    server = HTTPServer(("127.0.0.1", 8080), AntiEEHHandler)
    print("AntiEEH Web UI running at http://127.0.0.1:8080")
    server.serve_forever()


if __name__ == "__main__":
    main()
