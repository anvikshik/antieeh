"""Domain Randomization Wrapper for MarketGenerators."""

from __future__ import annotations

import numpy as np

from antieeh.core.schemas import MarketSnapshot, OrderFlow
from antieeh.generators.base import MarketGenerator, RegimeConfig


class DomainRandomizer:
    """Wraps a MarketGenerator and randomizes RegimeConfig parameters before each episode."""

    def __init__(self, inner: MarketGenerator) -> None:
        self.inner = inner

    def reset(self, seed: int, config: RegimeConfig) -> MarketSnapshot:
        rng = np.random.default_rng(seed)
        vol_mult = float(rng.uniform(0.6, 2.2))
        randomized_cfg = config.model_copy(
            update={"base_volatility": config.base_volatility * vol_mult}
        )
        return self.inner.reset(seed=seed, config=randomized_cfg)

    def step(self, order_flow: OrderFlow) -> MarketSnapshot:
        return self.inner.step(order_flow)
