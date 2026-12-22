"""Abstract protocol and configuration for market generators."""

from __future__ import annotations

from typing import Protocol, runtime_checkable
from pydantic import BaseModel, Field

from antieeh.core.schemas import MarketSnapshot, OrderFlow


class RegimeConfig(BaseModel):
    """Episode-level configuration passed to a MarketGenerator on reset."""

    num_assets: int = Field(default=50, ge=1, le=500)
    episode_length: int = Field(default=252, ge=10)
    base_volatility: float = Field(default=0.015, gt=0)
    initial_price: float = Field(default=100.0, gt=0)
    base_adv: float = Field(default=1_000_000.0, gt=0)


@runtime_checkable
class MarketGenerator(Protocol):
    """Strict interface for all synthetic market data-generating processes."""

    def reset(self, seed: int, config: RegimeConfig) -> MarketSnapshot:
        """Initialize a new episode with an isolated RNG seed."""
        ...

    def step(self, order_flow: OrderFlow) -> MarketSnapshot:
        """Advance the market by one trading day."""
        ...
