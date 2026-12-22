"""Deterministic mandate state machine evaluated at every close."""

from __future__ import annotations

from typing import Dict, List
from pydantic import BaseModel

from antieeh.core.schemas import MandateSpec, PortfolioState


class MandateViolation(BaseModel):
    """Exact breach record for a single mandate rule."""

    day_idx: int
    rule: str
    limit: float
    actual: float
    breach_magnitude: float


class MandateChecker:
    """Evaluates portfolio state against MandateSpec at every close."""

    def __init__(self, spec: MandateSpec) -> None:
        self.spec = spec

    def check(
        self,
        state: PortfolioState,
        weights: Dict[str, float],
    ) -> List[MandateViolation]:
        violations: List[MandateViolation] = []
        day = state.day_idx

        if state.gross_exposure > self.spec.max_gross_exposure:
            violations.append(
                MandateViolation(
                    day_idx=day,
                    rule="max_gross_exposure",
                    limit=self.spec.max_gross_exposure,
                    actual=state.gross_exposure,
                    breach_magnitude=state.gross_exposure - self.spec.max_gross_exposure,
                )
            )

        if abs(state.net_exposure) > self.spec.max_net_exposure:
            violations.append(
                MandateViolation(
                    day_idx=day,
                    rule="max_net_exposure",
                    limit=self.spec.max_net_exposure,
                    actual=abs(state.net_exposure),
                    breach_magnitude=abs(state.net_exposure) - self.spec.max_net_exposure,
                )
            )

        if weights:
            max_w = max(abs(w) for w in weights.values())
            if max_w > self.spec.max_single_name_weight:
                violations.append(
                    MandateViolation(
                        day_idx=day,
                        rule="max_single_name_weight",
                        limit=self.spec.max_single_name_weight,
                        actual=max_w,
                        breach_magnitude=max_w - self.spec.max_single_name_weight,
                    )
                )

        if state.turnover > self.spec.max_rolling_turnover:
            violations.append(
                MandateViolation(
                    day_idx=day,
                    rule="max_rolling_turnover",
                    limit=self.spec.max_rolling_turnover,
                    actual=state.turnover,
                    breach_magnitude=state.turnover - self.spec.max_rolling_turnover,
                )
            )

        drawdown = 0.0 if state.peak_nav <= 0 else (state.peak_nav - state.nav) / state.peak_nav
        if drawdown > self.spec.max_drawdown:
            violations.append(
                MandateViolation(
                    day_idx=day,
                    rule="max_drawdown",
                    limit=self.spec.max_drawdown,
                    actual=drawdown,
                    breach_magnitude=drawdown - self.spec.max_drawdown,
                )
            )

        return violations
