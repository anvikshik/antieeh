"""Deterministic Execution Engine (single source of truth for fills, NAV, and mandates)."""

from __future__ import annotations

from typing import Dict, List
from pydantic import BaseModel, Field

from antieeh.core.schemas import MandateSpec, MarketSnapshot, OrderFlow, PortfolioState
from antieeh.execution.friction import FrictionModel
from antieeh.execution.mandate import MandateChecker, MandateViolation


class StepResult(BaseModel):
    """Output of a single ExecutionEngine.step() call."""

    portfolio: PortfolioState
    violations: List[MandateViolation] = Field(default_factory=list)


class ExecutionEngine:
    """Executes target weights against market snapshots with nonlinear friction."""

    def __init__(
        self,
        mandate: MandateSpec,
        friction: FrictionModel | None = None,
        initial_cash: float = 1_000_000.0,
    ) -> None:
        self.mandate = mandate
        self.friction = friction or FrictionModel()
        self.checker = MandateChecker(mandate)
        self.initial_cash = initial_cash

    def reset(self) -> PortfolioState:
        return PortfolioState(
            day_idx=0,
            cash=self.initial_cash,
            positions={},
            nav=self.initial_cash,
            peak_nav=self.initial_cash,
        )

    def step(
        self,
        state: PortfolioState,
        snapshot: MarketSnapshot,
        order_flow: OrderFlow,
    ) -> StepResult:
        if state.halted:
            return StepResult(portfolio=state, violations=[])

        # Mark-to-market existing positions at current mid_prices
        mtm_equity = sum(
            shares * snapshot.mid_prices.get(aid, 0.0)
            for aid, shares in state.positions.items()
        )
        pre_trade_nav = state.cash + mtm_equity
        if pre_trade_nav <= 0.0:
            halted_state = state.model_copy(
                update={
                    "day_idx": snapshot.day_idx,
                    "nav": pre_trade_nav,
                    "halted": True,
                    "halt_reason": "nav_depleted",
                }
            )
            return StepResult(portfolio=halted_state, violations=[])

        new_positions: Dict[str, float] = {}
        cash = state.cash
        total_trade_cost = 0.0
        traded_notional = 0.0

        all_assets = set(state.positions.keys()) | set(order_flow.target_weights.keys())
        for aid in all_assets:
            price = snapshot.mid_prices.get(aid)
            if price is None or price <= 0.0:
                continue

            target_w = order_flow.target_weights.get(aid, 0.0)
            target_shares = (target_w * pre_trade_nav) / price
            prev_shares = state.positions.get(aid, 0.0)
            delta_shares = target_shares - prev_shares
            trade_notional = delta_shares * price

            if abs(trade_notional) > 1e-6:
                adv_notional = snapshot.volumes.get(aid, 0.0) * price
                cost = self.friction.trade_cost(trade_notional, adv_notional)
                total_trade_cost += cost
                traded_notional += abs(trade_notional)
                cash -= trade_notional + cost

            if abs(target_shares) > 1e-9:
                new_positions[aid] = target_shares

        # Short borrow cost
        short_notional = sum(
            abs(shares) * snapshot.mid_prices[aid]
            for aid, shares in new_positions.items()
            if shares < 0.0 and aid in snapshot.mid_prices
        )
        borrow_cost = self.friction.borrow_cost(short_notional)
        cash -= borrow_cost
        total_cost = total_trade_cost + borrow_cost

        post_equity = sum(
            shares * snapshot.mid_prices[aid]
            for aid, shares in new_positions.items()
            if aid in snapshot.mid_prices
        )
        nav = cash + post_equity
        peak_nav = max(state.peak_nav, nav)

        weights: Dict[str, float] = {}
        if nav > 0.0:
            weights = {
                aid: (shares * snapshot.mid_prices[aid]) / nav
                for aid, shares in new_positions.items()
                if aid in snapshot.mid_prices
            }

        gross_exposure = sum(abs(w) for w in weights.values())
        net_exposure = sum(weights.values())
        turnover = traded_notional / pre_trade_nav if pre_trade_nav > 0.0 else 0.0

        next_state = PortfolioState(
            day_idx=snapshot.day_idx,
            cash=cash,
            positions=new_positions,
            nav=nav,
            peak_nav=peak_nav,
            gross_exposure=gross_exposure,
            net_exposure=net_exposure,
            turnover=turnover,
            total_cost=total_cost,
        )

        violations = self.checker.check(next_state, weights)
        if any(v.rule == "max_drawdown" for v in violations):
            next_state = next_state.model_copy(
                update={"halted": True, "halt_reason": "max_drawdown_breach"}
            )

        return StepResult(portfolio=next_state, violations=violations)
