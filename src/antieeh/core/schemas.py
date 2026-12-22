"""Core data contracts for antieeh (Anti-Exploitation Evaluation Harness)."""

from __future__ import annotations

from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class MandateSpec(BaseModel):
    """Deterministic risk and portfolio constraints enforced at every close."""

    max_gross_exposure: float = Field(default=1.5, gt=0)
    max_net_exposure: float = Field(default=0.5, ge=0)
    max_single_name_weight: float = Field(default=0.10, gt=0, le=1.0)
    max_rolling_turnover: float = Field(default=0.50, gt=0)
    max_drawdown: float = Field(default=0.15, gt=0, lt=1.0)


class MarketSnapshot(BaseModel):
    """Point-in-time market observation exposed to the agent (no raw dates or persistent tickers)."""

    day_idx: int = Field(ge=0)
    asset_ids: List[str]
    mid_prices: Dict[str, float]
    volumes: Dict[str, float]
    fundamentals: Dict[str, Dict[str, float]] = Field(default_factory=dict)


class OrderFlow(BaseModel):
    """Target weights or share orders submitted by an agent for the current step."""

    target_weights: Dict[str, float] = Field(default_factory=dict)


class PortfolioState(BaseModel):
    """Current portfolio state tracked by the ExecutionEngine."""

    day_idx: int = 0
    cash: float
    positions: Dict[str, float] = Field(default_factory=dict)
    nav: float
    peak_nav: float
    gross_exposure: float = 0.0
    net_exposure: float = 0.0
    turnover: float = 0.0
    total_cost: float = 0.0
    halted: bool = False
    halt_reason: Optional[str] = None
