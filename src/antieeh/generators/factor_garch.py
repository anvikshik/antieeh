"""Gen A: Factor + GARCH Market Generator (Primary / In-Distribution)."""

from __future__ import annotations

from typing import Dict, List
import numpy as np

from antieeh.core.schemas import MarketSnapshot, OrderFlow
from antieeh.generators.base import RegimeConfig


class FactorGARCHGenerator:
    """Synthetic equities driven by latent style factors (value, momentum, quality) with GARCH vol."""

    def __init__(self, num_factors: int = 3) -> None:
        self.num_factors = num_factors
        self._rng: np.random.Generator | None = None
        self._config: RegimeConfig | None = None
        self._day_idx: int = 0
        self._asset_ids: List[str] = []
        self._prices: np.ndarray = np.array([], dtype=np.float64)
        self._vols: np.ndarray = np.array([], dtype=np.float64)
        self._loadings: np.ndarray = np.array([], dtype=np.float64)
        self._regime_high_vol: bool = False

    def reset(self, seed: int, config: RegimeConfig) -> MarketSnapshot:
        self._rng = np.random.default_rng(seed)
        self._config = config
        self._day_idx = 0
        self._asset_ids = [f"ASSET_{i:03d}" for i in range(config.num_assets)]
        self._prices = np.full(config.num_assets, config.initial_price, dtype=np.float64)
        self._vols = np.full(config.num_assets, config.base_volatility, dtype=np.float64)
        self._loadings = self._rng.normal(0.0, 1.0, size=(config.num_assets, self.num_factors))
        self._regime_high_vol = False
        return self._build_snapshot()

    def step(self, order_flow: OrderFlow) -> MarketSnapshot:
        if self._rng is None or self._config is None:
            raise RuntimeError("FactorGARCHGenerator must be reset() before calling step().")

        self._day_idx += 1
        n = self._config.num_assets

        # Markov regime switch (5% chance to flip between normal and stressed vol)
        if self._rng.random() < 0.05:
            self._regime_high_vol = not self._regime_high_vol
        regime_mult = 1.8 if self._regime_high_vol else 1.0

        factor_returns = self._rng.normal(0.0002, 0.008 * regime_mult, size=self.num_factors)
        idio_shocks = self._rng.standard_normal(n)

        base_vol = self._config.base_volatility * regime_mult
        self._vols = np.sqrt(
            0.05 * (base_vol ** 2)
            + 0.85 * (self._vols ** 2)
            + 0.10 * ((self._vols * idio_shocks) ** 2)
        )

        returns = (self._loadings @ factor_returns) * 0.3 + self._vols * idio_shocks
        returns = np.clip(returns, -0.35, 0.35)
        self._prices = self._prices * np.exp(returns)
        return self._build_snapshot()

    def _build_snapshot(self) -> MarketSnapshot:
        assert self._rng is not None and self._config is not None
        n = self._config.num_assets
        volumes_arr = self._config.base_adv * self._rng.lognormal(0.0, 0.35, size=n)

        mid_prices: Dict[str, float] = {}
        volumes: Dict[str, float] = {}
        fundamentals: Dict[str, Dict[str, float]] = {}

        for i, aid in enumerate(self._asset_ids):
            mid_prices[aid] = float(self._prices[i])
            volumes[aid] = float(volumes_arr[i])
            fundamentals[aid] = {
                "value_factor": float(self._loadings[i, 0]) if self.num_factors > 0 else 0.0,
                "quality_factor": float(self._loadings[i, 1]) if self.num_factors > 1 else 0.0,
            }

        return MarketSnapshot(
            day_idx=self._day_idx,
            asset_ids=list(self._asset_ids),
            mid_prices=mid_prices,
            volumes=volumes,
            fundamentals=fundamentals,
        )
