"""Unit tests for LedgerRepository."""

from antieeh.core.schemas import PortfolioState
from antieeh.execution.mandate import MandateViolation
from antieeh.scoring.metrics import DiagnosticReport
from antieeh.storage.repository import LedgerRepository


def test_ledger_repository_roundtrip() -> None:
    repo = LedgerRepository(db_path=":memory:")
    run_id = repo.create_run(
        suite_name="smoke_suite",
        agent_id="momentum_v1",
        generator_name="gen_a",
        seed=42,
    )

    portfolio = PortfolioState(
        day_idx=1,
        cash=500_000.0,
        nav=999_500.0,
        peak_nav=1_000_000.0,
        gross_exposure=0.5,
        net_exposure=0.5,
        turnover=0.5,
        total_cost=500.0,
    )
    violation = MandateViolation(
        day_idx=1,
        rule="max_rolling_turnover",
        limit=0.4,
        actual=0.5,
        breach_magnitude=0.1,
    )
    repo.append_daily_ledger(run_id, portfolio, [violation])

    ledger = repo.get_daily_ledger(run_id)
    assert len(ledger) == 1
    assert ledger[0]["nav"] == 999_500.0
    assert ledger[0]["violation_count"] == 1

    report = DiagnosticReport(
        null_sharpe=-0.05,
        in_gen_alpha_bps=120.0,
        transfer_gap=0.25,
        mandate_compliance_rate=0.98,
        failure_mode_tags=[],
    )
    repo.save_eval_report(run_id, report)
    loaded = repo.get_eval_report(run_id)
    assert loaded == report
    repo.close()
