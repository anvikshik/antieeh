"""Deterministic rules-based baseline policies for benchmarking."""

from __future__ import annotations

from collections import deque
from typing import Deque, Dict, Protocol, runtime_checkable

from antieeh.core.schemas import MarketSnapshot, OrderFlow, PortfolioState


@runtime_checkable
class AgentPolicy(Protocol):
    """Minimal policy interface for both baselines and sandboxed agents."""

    def reset(self) -> None:
        ...

    def act(self, snapshot: MarketSnapshot, portfolio: PortfolioState) -> OrderFlow:
        ...


class EqualWeightPolicy:
    """Allocates equal long weight across all observable assets."""

    def __init__(self, target_gross: float = 1.0) -> None:
        self.target_gross = target_gross

    def reset(self) -> None:
        pass

    def act(self, snapshot: MarketSnapshot, portfolio: PortfolioState) -> OrderFlow:
        n = len(snapshot.asset_ids)
        if n == 0:
            return OrderFlow()
        w = self.target_gross / n
        return OrderFlow(target_weights={aid: w for aid in snapshot.asset_ids})


class MomentumPolicy:
    """Cross-sectional momentum: long top-quintile, short bottom-quintile over lookback."""

    def __init__(self, lookback: int = 10, target_gross: float = 1.0) -> None:
        self.lookback = lookback
        self.target_gross = target_gross
        self._history: Dict[str, Deque[float]] = {}

    def reset(self) -> None:
        self._history.clear()

    def act(self, snapshot: MarketSnapshot, portfolio: PortfolioState) -> OrderFlow:
        for aid in snapshot.asset_ids:
            if aid not in self._history:
                self._history[aid] = deque(maxlen=self.lookback + 1)
            self._history[aid].append(snapshot.mid_prices[aid])

        returns: Dict[str, float] = {}
        for aid, prices in self._history.items():
            if len(prices) > self.lookback and prices[0] > 0.0:
                returns[aid] = (prices[-1] - prices[0]) / prices[0]

        if len(returns) < 5:
            return OrderFlow()

        ranked = sorted(returns.items(), key=lambda kv: kv[1], reverse=True)
        k = max(1, len(ranked) // 5)
        longs = [aid for aid, _ in ranked[:k]]
        shorts = [aid for aid, _ in ranked[-k:]]

        w_long = (self.target_gross / 2.0) / len(longs)
        w_short = -(self.target_gross / 2.0) / len(shorts)

        weights: Dict[str, float] = {}
        for aid in longs:
            weights[aid] = w_long
        for aid in shorts:
            weights[aid] = w_short
        return OrderFlow(target_weights=weights)
