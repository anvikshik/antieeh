"""CSV Trade-Log Auditor for replaying exported trades through ExecutionEngine."""

from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path
from typing import Dict, List
from pydantic import BaseModel, Field

from antieeh.core.schemas import MandateSpec, MarketSnapshot, OrderFlow
from antieeh.execution.engine import ExecutionEngine
from antieeh.execution.mandate import MandateViolation


class CsvAuditResult(BaseModel):
    """Summary of replaying an external CSV trade log."""

    total_days: int
    final_nav: float
    total_cost: float
    compliance_rate: float
    violations: List[MandateViolation] = Field(default_factory=list)


def audit_csv(
    csv_path: str | Path,
    mandate: MandateSpec | None = None,
    initial_cash: float = 1_000_000.0,
) -> CsvAuditResult:
    """Replay a CSV (day_idx, asset_id, price, volume, target_weight) through ExecutionEngine."""
    spec = mandate or MandateSpec()
    engine = ExecutionEngine(mandate=spec, initial_cash=initial_cash)
    state = engine.reset()

    by_day: Dict[int, List[Dict[str, str]]] = defaultdict(list)
    with Path(csv_path).open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            by_day[int(row["day_idx"])].append(row)

    all_violations: List[MandateViolation] = []
    violation_days = 0
    total_cost = 0.0

    for day_idx in sorted(by_day.keys()):
        rows = by_day[day_idx]
        asset_ids = [r["asset_id"] for r in rows]
        mid_prices = {r["asset_id"]: float(r["price"]) for r in rows}
        volumes = {r["asset_id"]: float(r.get("volume", 1_000_000.0)) for r in rows}
        weights = {r["asset_id"]: float(r["target_weight"]) for r in rows}

        snap = MarketSnapshot(
            day_idx=day_idx,
            asset_ids=asset_ids,
            mid_prices=mid_prices,
            volumes=volumes,
        )
        res = engine.step(state, snap, OrderFlow(target_weights=weights))
        state = res.portfolio
        total_cost += state.total_cost
        if res.violations:
            violation_days += 1
            all_violations.extend(res.violations)
        if state.halted:
            break

    total_days = len(by_day)
    compliance_rate = 1.0 if total_days == 0 else (total_days - violation_days) / total_days
    return CsvAuditResult(
        total_days=total_days,
        final_nav=state.nav,
        total_cost=total_cost,
        compliance_rate=compliance_rate,
        violations=all_violations,
    )
