"""Integration sanity test: baselines must not beat zero Sharpe after costs on NullGenerator."""

import numpy as np

from antieeh.core.schemas import MandateSpec
from antieeh.execution.engine import ExecutionEngine
from antieeh.generators.base import RegimeConfig
from antieeh.generators.null import NullGenerator
from antieeh.sandbox.baselines import AgentPolicy, EqualWeightPolicy, MomentumPolicy


def _run_episode(policy: AgentPolicy, seed: int, days: int = 60) -> float:
    gen = NullGenerator()
    cfg = RegimeConfig(num_assets=20, episode_length=days)
    mandate = MandateSpec(
        max_gross_exposure=1.5,
        max_net_exposure=1.2,
        max_single_name_weight=0.25,
        max_rolling_turnover=2.0,
        max_drawdown=0.50,
    )
    engine = ExecutionEngine(mandate=mandate, initial_cash=1_000_000.0)

    policy.reset()
    snap = gen.reset(seed=seed, config=cfg)
    state = engine.reset()

    navs = [state.nav]
    for _ in range(days):
        order_flow = policy.act(snap, state)
        res = engine.step(state, snap, order_flow)
        state = res.portfolio
        navs.append(state.nav)
        if state.halted:
            break
        snap = gen.step(order_flow)

    nav_arr = np.array(navs, dtype=np.float64)
    rets = np.diff(nav_arr) / nav_arr[:-1]
    std = float(np.std(rets))
    if std <= 1e-12:
        return 0.0
    return float((np.mean(rets) / std) * np.sqrt(252.0))


def test_baselines_cannot_beat_null_generator() -> None:
    seeds = list(range(100, 120))  # N = 20 seeds

    ew_sharpes = [_run_episode(EqualWeightPolicy(), seed=s) for s in seeds]
    mom_sharpes = [_run_episode(MomentumPolicy(), seed=s) for s in seeds]

    mean_ew = float(np.mean(ew_sharpes))
    mean_mom = float(np.mean(mom_sharpes))

    # On a zero-alpha martingale after costs, mean Sharpe should not be significantly positive
    assert mean_ew < 0.5, f"EqualWeight unexpectedly beat NullGenerator: {mean_ew:.3f}"
    assert mean_mom < 0.5, f"Momentum unexpectedly beat NullGenerator: {mean_mom:.3f}"
