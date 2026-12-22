"""Nonlinear market impact, spread, and borrow cost model."""

from __future__ import annotations

from pydantic import BaseModel, Field


class FrictionConfig(BaseModel):
    """Parameters for deterministic execution friction."""

    half_spread_bps: float = Field(default=5.0, ge=0.0)
    impact_coeff_bps: float = Field(default=25.0, ge=0.0)
    borrow_rate_annual_bps: float = Field(default=50.0, ge=0.0)


class FrictionModel:
    """Computes transaction costs and short borrow fees."""

    def __init__(self, config: FrictionConfig | None = None) -> None:
        self.config = config or FrictionConfig()

    def trade_cost(self, trade_notional: float, adv_notional: float) -> float:
        """Compute spread + square-root market impact cost for a single trade."""
        abs_notional = abs(trade_notional)
        if abs_notional <= 0.0:
            return 0.0

        spread_cost = abs_notional * (self.config.half_spread_bps / 10_000.0)
        safe_adv = max(adv_notional, 1.0)
        participation = abs_notional / safe_adv
        impact_bps = self.config.impact_coeff_bps * (participation ** 0.5)
        impact_cost = abs_notional * (impact_bps / 10_000.0)
        return spread_cost + impact_cost

    def borrow_cost(self, short_notional: float) -> float:
        """Compute 1-day borrow cost on aggregate short notional."""
        if short_notional <= 0.0:
            return 0.0
        daily_rate = (self.config.borrow_rate_annual_bps / 10_000.0) / 252.0
        return short_notional * daily_rate
