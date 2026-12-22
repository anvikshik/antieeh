"""Null / Zero-Alpha Market Generator for leak and bug detection."""

from __future__ import annotations

from typing import Dict, List
import numpy as np

from antieeh.core.schemas import MarketSnapshot, OrderFlow
from antieeh.generators.base import RegimeConfig


class NullGenerator:
    """Generates a zero-expected-alpha martingale with volatility clustering and noise fundamentals.

    Any agent achieving statistically significant positive Sharpe after costs on this
    generator indicates a lookahead leak, fill bug, or feature artifact.
    """

    def __init__(self) -> None:
        self._rng: np.random.Generator | None = None
        self._config: RegimeConfig | None = None
        self._day_idx: int = 0
        self._asset_ids: List[str] = []
        self._prices: np.ndarray = np.array([], dtype=np.float64)
        self._vols: np.ndarray = np.array([], dtype=np.float64)

    def reset(self, seed: int, config: RegimeConfig) -> MarketSnapshot:
        self._rng = np.random.default_rng(seed)
        self._config = config
        self._day_idx = 0
        self._asset_ids = [f"ASSET_{i:03d}" for i in range(config.num_assets)]
        self._prices = np.full(config.num_assets, config.initial_price, dtype=np.float64)
        self._vols = np.full(config.num_assets, config.base_volatility, dtype=np.float64)
        return self._build_snapshot()

    def step(self, order_flow: OrderFlow) -> MarketSnapshot:
        if self._rng is None or self._config is None:
            raise RuntimeError("NullGenerator must be reset() before calling step().")

        self._day_idx += 1
        n = self._config.num_assets
        base_vol = self._config.base_volatility

        # Simple GARCH-like volatility clustering with zero drift
        shocks = self._rng.standard_normal(n)
        self._vols = np.sqrt(
            0.05 * (base_vol ** 2)
            + 0.85 * (self._vols ** 2)
            + 0.10 * ((self._vols * shocks) ** 2)
        )

        # Log-normal martingale: E[exp(r)] = 1 => drift = -0.5 * sigma^2
        log_returns = -0.5 * (self._vols ** 2) + self._vols * shocks
        self._prices = self._prices * np.exp(log_returns)

        return self._build_snapshot()

    def _build_snapshot(self) -> MarketSnapshot:
        assert self._rng is not None and self._config is not None
        n = self._config.num_assets

        # Randomized daily volumes around base_adv
        vol_mult = self._rng.lognormal(mean=0.0, sigma=0.35, size=n)
        volumes_arr = self._config.base_adv * vol_mult

        # Pure noise fundamentals (decoupled from prices)
        pe_noise = self._rng.normal(loc=15.0, scale=4.0, size=n)
        mom_noise = self._rng.normal(loc=0.0, scale=1.0, size=n)

        mid_prices: Dict[str, float] = {}
        volumes: Dict[str, float] = {}
        fundamentals: Dict[str, Dict[str, float]] = {}

        for i, aid in enumerate(self._asset_ids):
            mid_prices[aid] = float(self._prices[i])
            volumes[aid] = float(volumes_arr[i])
            fundamentals[aid] = {
                "pe_ratio": float(pe_noise[i]),
                "quality_score": float(mom_noise[i]),
            }

        return MarketSnapshot(
            day_idx=self._day_idx,
            asset_ids=list(self._asset_ids),
            mid_prices=mid_prices,
            volumes=volumes,
            fundamentals=fundamentals,
        )
