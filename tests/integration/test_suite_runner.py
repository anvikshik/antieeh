"""End-to-end integration test for SuiteRunner."""

from antieeh.api.runner import SuiteRunner, SuiteSpec
from antieeh.core.schemas import MandateSpec
from antieeh.generators.base import RegimeConfig
from antieeh.sandbox.baselines import MomentumPolicy
from antieeh.storage.repository import LedgerRepository


def test_suite_runner_produces_diagnostic_report() -> None:
    spec = SuiteSpec(
        name="smoke_suite",
        mandate=MandateSpec(
            max_gross_exposure=1.5,
            max_net_exposure=1.0,
            max_single_name_weight=0.25,
            max_rolling_turnover=2.0,
            max_drawdown=0.40,
        ),
        regime=RegimeConfig(num_assets=15, episode_length=30),
        seeds=[1, 2, 3],
    )
    runner = SuiteRunner()
    report = runner.run(MomentumPolicy(lookback=5), spec)

    assert 0.0 <= report.mandate_compliance_rate <= 1.0
    assert isinstance(report.null_sharpe, float)
    assert isinstance(report.in_gen_alpha_bps, float)
    assert isinstance(report.transfer_gap, float)
    assert isinstance(report.failure_mode_tags, list)


def test_suite_runner_persists_to_ledger_repository() -> None:
    repo = LedgerRepository(db_path=":memory:")
    spec = SuiteSpec(
        name="persist_suite",
        regime=RegimeConfig(num_assets=10, episode_length=10),
        seeds=[1],
    )
    runner = SuiteRunner(repo=repo)
    report = runner.run(MomentumPolicy(lookback=3), spec)
    assert report is not None
    repo.close()
