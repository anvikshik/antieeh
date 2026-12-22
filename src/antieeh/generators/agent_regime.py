"""Gen B: Agent-Based / Regime-Switching Holdout Generator."""

from __future__ import annotations

from typing import Dict, List
import numpy as np

from antieeh.core.schemas import MarketSnapshot, OrderFlow
from antieeh.generators.base import RegimeConfig


class AgentRegimeGenerator:
    """Out-of-generator holdout: mean-reverting fundamentals + jump-diffusion shocks."""

    def __init__(self, jump_prob: float = 0.03) -> None:
        self.jump_prob = jump_prob
        self._rng: np.random.Generator | None = None
        self._config: RegimeConfig | None = None
        self._day_idx: int = 0
        self._asset_ids: List[str] = []
        self._prices: np.ndarray = np.array([], dtype=np.float64)
        self._fair_values: np.ndarray = np.array([], dtype=np.float64)

    def reset(self, seed: int, config: RegimeConfig) -> MarketSnapshot:
        self._rng = np.random.default_rng(seed)
        self._config = config
        self._day_idx = 0
        self._asset_ids = [f"ASSET_{i:03d}" for i in range(config.num_assets)]
        self._prices = np.full(config.num_assets, config.initial_price, dtype=np.float64)
        self._fair_values = np.full(config.num_assets, config.initial_price, dtype=np.float64)
        return self._build_snapshot()

    def step(self, order_flow: OrderFlow) -> MarketSnapshot:
        if self._rng is None or self._config is None:
            raise RuntimeError("AgentRegimeGenerator must be reset() before calling step().")

        self._day_idx += 1
        n = self._config.num_assets

        # Fair values evolve via random walk with occasional jumps
        fv_shocks = self._rng.normal(0.0, self._config.base_volatility * 0.5, size=n)
        jumps = np.where(
            self._rng.random(n) < self.jump_prob,
            self._rng.normal(0.0, 0.06, size=n),
            0.0,
        )
        self._fair_values = self._fair_values * np.exp(fv_shocks + jumps)

        # Prices mean-revert toward fair value + noise
        mispricing = np.log(self._fair_values / self._prices)
        noise = self._rng.normal(0.0, self._config.base_volatility, size=n)
        returns = np.clip(0.15 * mispricing + noise, -0.35, 0.35)
        self._prices = self._prices * np.exp(returns)

        return self._build_snapshot()

    def _build_snapshot(self) -> MarketSnapshot:
        assert self._rng is not None and self._config is not None
        n = self._config.num_assets
        volumes_arr = self._config.base_adv * self._rng.lognormal(0.0, 0.40, size=n)

        mid_prices: Dict[str, float] = {}
        volumes: Dict[str, float] = {}
        fundamentals: Dict[str, Dict[str, float]] = {}

        for i, aid in enumerate(self._asset_ids):
            mid_prices[aid] = float(self._prices[i])
            volumes[aid] = float(volumes_arr[i])
            fundamentals[aid] = {
                "noisy_fv_ratio": float((self._fair_values[i] / self._prices[i]) + self._rng.normal(0.0, 0.05)),
            }

        return MarketSnapshot(
            day_idx=self._day_idx,
            asset_ids=list(self._asset_ids),
            mid_prices=mid_prices,
            volumes=volumes,
            fundamentals=fundamentals,
        )
