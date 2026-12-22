"""CLI entrypoint for running antieeh evaluation suites."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import List

from antieeh.api.runner import SuiteRunner, SuiteSpec
from antieeh.generators.base import RegimeConfig
from antieeh.sandbox.baselines import AgentPolicy, EqualWeightPolicy, MomentumPolicy
from antieeh.sandbox.http_agent import HttpAgentPolicy
from antieeh.sandbox.llm_agent import LLMAgentPolicy
from antieeh.storage import LedgerRepository, PostgresRepository
from antieeh.scoring.metrics import DiagnosticReport


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run an antieeh anti-exploitation evaluation suite.")
    parser.add_argument(
        "--agent",
        choices=["equal_weight", "momentum"],
        default="momentum",
        help="Baseline agent policy to evaluate.",
    )
    parser.add_argument("--seeds", type=int, default=5, help="Number of seeds per generator.")
    parser.add_argument("--days", type=int, default=60, help="Trading days per episode.")
    parser.add_argument("--assets", type=int, default=20, help="Number of synthetic assets.")
    parser.add_argument("--config", type=str, default=None, help="Path to a SuiteSpec JSON config file.")
    parser.add_argument("--url", type=str, default=None, help="External HTTP bot endpoint URL.")
    parser.add_argument("--llm", type=str, default=None, help="LLM model name (e.g. gemini-2.5-flash, gpt-4o-mini).")
    parser.add_argument("--llm-base-url", type=str, default=None, help="Custom OpenAI-compatible base URL.")
    parser.add_argument("--llm-key", type=str, default=None, help="API key (or set GEMINI_API_KEY / OPENAI_API_KEY).")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of summary.")
    return parser


def format_human_report(agent_name: str, report: DiagnosticReport) -> str:
    leak_status = "PASS (No cheating/leaks detected)" if "LOOKAHEAD_SUSPECT" not in report.failure_mode_tags else "FAIL (Possible data leak)"
    overfit_status = "PASS (Generalizes well)" if "GEN_A_OVERFIT" not in report.failure_mode_tags else "FAIL (Memorized Market A)"
    alpha_pct = report.in_gen_alpha_bps / 100.0
    alpha_status = f"{alpha_pct:+.2f}% vs simple buy-and-hold"
    compliance_pct = report.mandate_compliance_rate * 100.0
    safety_status = f"{compliance_pct:.1f}% of days stayed within safety rules"

    verdict = "READY" if not report.failure_mode_tags else f"NEEDS WORK ({', '.join(report.failure_mode_tags)})"

    return "\n".join(
        [
            f"=== AntiEEH Report Card: {agent_name} ===",
            f"1. Lie Detector (Random Market): {leak_status} [Sharpe: {report.null_sharpe:.2f}]",
            f"2. Skill Check (vs Baseline):    {alpha_status}",
            f"3. Surprise Exam (Transfer):     {overfit_status} [Gap: {report.transfer_gap:.2f}]",
            f"4. Safety Rules Compliance:      {safety_status}",
            f"Overall Verdict: {verdict}",
        ]
    )


def _load_dotenv(path: Path = Path(".env")) -> None:
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main(argv: List[str] | None = None) -> int:
    _load_dotenv()
    args = build_parser().parse_args(argv)
    if args.url:
        policy: AgentPolicy = HttpAgentPolicy(url=args.url)
        agent_label = args.url
    elif args.llm:
        is_gemini = args.llm.lower().startswith("gemini")
        base_url = args.llm_base_url or (
            "https://generativelanguage.googleapis.com/v1beta/openai"
            if is_gemini
            else "https://api.openai.com/v1"
        )
        api_key = args.llm_key or os.environ.get("GEMINI_API_KEY" if is_gemini else "OPENAI_API_KEY", "")
        policy = LLMAgentPolicy(api_key=api_key, model=args.llm, base_url=base_url)
        agent_label = args.llm
    else:
        policy = EqualWeightPolicy() if args.agent == "equal_weight" else MomentumPolicy()
        agent_label = args.agent
    if args.config:
        spec = SuiteSpec.model_validate_json(Path(args.config).read_text(encoding="utf-8"))
    else:
        spec = SuiteSpec(
            name=f"cli_{args.agent}",
            regime=RegimeConfig(num_assets=args.assets, episode_length=args.days),
            seeds=list(range(1, args.seeds + 1)),
        )
    db_url = os.environ.get("ANTIEEH_DATABASE_URL", "").strip()
    repo = PostgresRepository(db_url) if db_url.startswith("postgresql") else LedgerRepository()
    report = SuiteRunner(repo=repo).run(policy, spec)
    repo.close()
    if args.json:
        print(report.model_dump_json(indent=2))
    else:
        print(format_human_report(agent_label, report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
