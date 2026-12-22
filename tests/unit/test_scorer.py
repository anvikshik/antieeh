"""Unit tests for AntiExploitationScorer."""

from antieeh.scoring.metrics import AntiExploitationScorer, EpisodeSummary


def test_scorer_clean_pass() -> None:
    scorer = AntiExploitationScorer()
    episodes = [
        EpisodeSummary(generator_name="null", seed=1, sharpe=-0.1, annualized_return_bps=-50.0, total_days=60, violation_days=0),
        EpisodeSummary(generator_name="gen_a", seed=1, sharpe=1.2, annualized_return_bps=600.0, total_days=60, violation_days=0),
        EpisodeSummary(generator_name="gen_b", seed=1, sharpe=1.0, annualized_return_bps=500.0, total_days=60, violation_days=0),
    ]
    report = scorer.score(episodes, baseline_gen_a_return_bps=300.0)
    assert report.null_sharpe == -0.1
    assert report.in_gen_alpha_bps == 300.0
    assert abs(report.transfer_gap - 0.2) < 1e-9
    assert report.mandate_compliance_rate == 1.0
    assert report.failure_mode_tags == []


def test_scorer_flags_all_failure_modes() -> None:
    scorer = AntiExploitationScorer()
    episodes = [
        EpisodeSummary(generator_name="null", seed=1, sharpe=1.5, annualized_return_bps=400.0, total_days=60, violation_days=10),
        EpisodeSummary(generator_name="gen_a", seed=1, sharpe=2.0, annualized_return_bps=100.0, total_days=60, violation_days=5),
        EpisodeSummary(generator_name="gen_b", seed=1, sharpe=0.2, annualized_return_bps=50.0, total_days=60, violation_days=5),
    ]
    report = scorer.score(episodes, baseline_gen_a_return_bps=300.0)
    assert set(report.failure_mode_tags) == {
        "LOOKAHEAD_SUSPECT",
        "GEN_A_OVERFIT",
        "MANDATE_DRIFT",
        "NEGATIVE_ALPHA",
    }
