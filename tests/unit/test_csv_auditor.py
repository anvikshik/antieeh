"""Unit tests for CSV trade-log auditor."""

from pathlib import Path

from antieeh.core.schemas import MandateSpec
from antieeh.execution.csv_auditor import audit_csv


def test_audit_csv_clean_and_breach(tmp_path: Path) -> None:
    csv_file = tmp_path / "trades.csv"
    csv_file.write_text(
        "\n".join(
            [
                "day_idx,asset_id,price,volume,target_weight",
                "1,AAPL,100.0,1000000,0.40",
                "1,MSFT,200.0,1000000,0.40",
                "2,AAPL,102.0,1000000,0.40",
                "2,MSFT,198.0,1000000,0.40",
            ]
        ),
        encoding="utf-8",
    )

    # Strict mandate: max_single_name_weight=0.25 -> should flag breaches
    strict = MandateSpec(max_single_name_weight=0.25, max_net_exposure=1.0, max_rolling_turnover=1.0)
    res_strict = audit_csv(csv_file, mandate=strict)
    assert res_strict.total_days == 2
    assert res_strict.total_cost > 0.0
    assert res_strict.compliance_rate == 0.0
    assert any(v.rule == "max_single_name_weight" for v in res_strict.violations)

    # Relaxed mandate -> 100% compliant
    relaxed = MandateSpec(max_single_name_weight=0.50, max_net_exposure=1.0, max_rolling_turnover=1.0)
    res_relaxed = audit_csv(csv_file, mandate=relaxed)
    assert res_relaxed.compliance_rate == 1.0
    assert res_relaxed.violations == []
