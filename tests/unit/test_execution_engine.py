"""Unit tests for ExecutionEngine, FrictionModel, and MandateChecker."""

from antieeh.core.schemas import MandateSpec, MarketSnapshot, OrderFlow
from antieeh.execution.engine import ExecutionEngine
from antieeh.execution.friction import FrictionConfig, FrictionModel


def _make_snapshot(day_idx: int, price: float = 100.0, volume: float = 1_000_000.0) -> MarketSnapshot:
    return MarketSnapshot(
        day_idx=day_idx,
        asset_ids=["ASSET_000", "ASSET_001"],
        mid_prices={"ASSET_000": price, "ASSET_001": price},
        volumes={"ASSET_000": volume, "ASSET_001": volume},
    )


def test_execution_engine_applies_friction_and_updates_nav() -> None:
    mandate = MandateSpec(
        max_gross_exposure=1.5,
        max_net_exposure=1.1,
        max_single_name_weight=0.6,
        max_rolling_turnover=1.5,
    )
    friction = FrictionModel(FrictionConfig(half_spread_bps=5.0, impact_coeff_bps=25.0))
    engine = ExecutionEngine(mandate=mandate, friction=friction, initial_cash=1_000_000.0)

    state = engine.reset()
    snap = _make_snapshot(day_idx=1, price=100.0)
    res = engine.step(state, snap, OrderFlow(target_weights={"ASSET_000": 0.5, "ASSET_001": 0.5}))

    assert res.portfolio.total_cost > 0.0
    assert res.portfolio.nav < 1_000_000.0
    assert abs(res.portfolio.gross_exposure - 1.0) < 1e-2
    assert res.violations == []


def test_mandate_checker_catches_exposure_and_weight_breaches() -> None:
    mandate = MandateSpec(
        max_gross_exposure=1.0,
        max_net_exposure=0.5,
        max_single_name_weight=0.25,
        max_rolling_turnover=2.0,
    )
    engine = ExecutionEngine(mandate=mandate, initial_cash=1_000_000.0)
    state = engine.reset()

    snap = _make_snapshot(day_idx=1, price=100.0)
    res = engine.step(state, snap, OrderFlow(target_weights={"ASSET_000": 0.8, "ASSET_001": 0.4}))

    rules = {v.rule for v in res.violations}
    assert "max_gross_exposure" in rules
    assert "max_net_exposure" in rules
    assert "max_single_name_weight" in rules


def test_drawdown_kill_switch_halts_portfolio() -> None:
    mandate = MandateSpec(max_drawdown=0.10, max_single_name_weight=1.0, max_net_exposure=1.0, max_rolling_turnover=2.0)
    engine = ExecutionEngine(mandate=mandate, initial_cash=1_000_000.0)
    state = engine.reset()

    # Day 1: go 100% long ASSET_000 at 100
    res1 = engine.step(state, _make_snapshot(1, price=100.0), OrderFlow(target_weights={"ASSET_000": 1.0}))
    assert not res1.portfolio.halted

    # Day 2: price drops 20% -> exceeds 10% max_drawdown
    res2 = engine.step(res1.portfolio, _make_snapshot(2, price=80.0), OrderFlow(target_weights={"ASSET_000": 1.0}))
    assert res2.portfolio.halted is True
    assert res2.portfolio.halt_reason == "max_drawdown_breach"
    assert any(v.rule == "max_drawdown" for v in res2.violations)
