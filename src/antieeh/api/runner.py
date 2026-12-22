"""End-to-end SuiteRunner orchestrating generators, execution, and scoring."""

from __future__ import annotations

from typing import Dict, List
import numpy as np
from pydantic import BaseModel, Field

from antieeh.core.schemas import MandateSpec
from antieeh.execution.engine import ExecutionEngine
from antieeh.generators import (
    AgentRegimeGenerator,
    DomainRandomizer,
    FactorGARCHGenerator,
    MarketGenerator,
    NullGenerator,
    RegimeConfig,
)
from antieeh.sandbox import AgentPolicy, EqualWeightPolicy, ObservationSanitizer
from antieeh.scoring.metrics import AntiExploitationScorer, DiagnosticReport, EpisodeSummary
from antieeh.storage.repository import LedgerRepository


class SuiteSpec(BaseModel):
    """Configuration for a full anti-exploitation evaluation suite."""

    name: str = "default_suite"
    mandate: MandateSpec = Field(default_factory=MandateSpec)
    regime: RegimeConfig = Field(default_factory=RegimeConfig)
    seeds: List[int] = Field(default_factory=lambda: list(range(1, 11)))
    use_domain_randomization: bool = True


class SuiteRunner:
    """Runs an AgentPolicy across Null, Gen A, and Gen B and returns a DiagnosticReport."""

    def __init__(
        self,
        scorer: AntiExploitationScorer | None = None,
        repo: LedgerRepository | None = None,
    ) -> None:
        self.scorer = scorer or AntiExploitationScorer()
        self.repo = repo

    def run(self, policy: AgentPolicy, spec: SuiteSpec) -> DiagnosticReport:
        episodes: List[EpisodeSummary] = []

        for gen_name in ("null", "gen_a", "gen_b"):
            for seed in spec.seeds:
                gen = self._make_generator(gen_name, spec.use_domain_randomization)
                episodes.append(self._run_single(policy, gen, gen_name, seed, spec))

        # Benchmark baseline on Gen A
        baseline = EqualWeightPolicy()
        baseline_rets: List[float] = []
        for seed in spec.seeds:
            gen_a = self._make_generator("gen_a", spec.use_domain_randomization)
            ep = self._run_single(baseline, gen_a, "gen_a", seed, spec)
            baseline_rets.append(ep.annualized_return_bps)

        baseline_gen_a_bps = float(np.mean(baseline_rets)) if baseline_rets else 0.0
        report = self.scorer.score(episodes, baseline_gen_a_return_bps=baseline_gen_a_bps)
        if self.repo is not None:
            suite_run_id = self.repo.create_run(
                suite_name=spec.name,
                agent_id=type(policy).__name__,
                generator_name="suite",
                seed=spec.seeds[0] if spec.seeds else 0,
            )
            self.repo.save_eval_report(suite_run_id, report)
        return report

    def _make_generator(self, name: str, randomize: bool) -> MarketGenerator:
        registry: Dict[str, MarketGenerator] = {
            "null": NullGenerator(),
            "gen_a": FactorGARCHGenerator(),
            "gen_b": AgentRegimeGenerator(),
        }
        gen = registry[name]
        return DomainRandomizer(gen) if randomize else gen

    def _run_single(
        self,
        policy: AgentPolicy,
        gen: MarketGenerator,
        gen_name: str,
        seed: int,
        spec: SuiteSpec,
    ) -> EpisodeSummary:
        engine = ExecutionEngine(mandate=spec.mandate, initial_cash=1_000_000.0)
        policy.reset()
        snap = gen.reset(seed=seed, config=spec.regime)
        sanitizer = ObservationSanitizer(seed=seed, asset_ids=snap.asset_ids)
        state = engine.reset()

        run_id = (
            self.repo.create_run(
                suite_name=spec.name,
                agent_id=type(policy).__name__,
                generator_name=gen_name,
                seed=seed,
            )
            if self.repo is not None
            else None
        )

        navs = [state.nav]
        violation_days = 0
        total_days = 0

        for _ in range(spec.regime.episode_length):
            sanitized_snap = sanitizer.sanitize_snapshot(snap)
            raw_order_flow = policy.act(sanitized_snap, state)
            order_flow = sanitizer.unsanitize_order_flow(raw_order_flow)
            res = engine.step(state, snap, order_flow)
            state = res.portfolio
            if run_id is not None and self.repo is not None:
                self.repo.append_daily_ledger(run_id, state, res.violations)
            navs.append(state.nav)
            total_days += 1
            if res.violations:
                violation_days += 1
            if state.halted:
                break
            snap = gen.step(order_flow)

        nav_arr = np.array(navs, dtype=np.float64)
        rets = np.diff(nav_arr) / nav_arr[:-1]
        std = float(np.std(rets)) if len(rets) > 0 else 0.0
        mean_ret = float(np.mean(rets)) if len(rets) > 0 else 0.0
        sharpe = (mean_ret / std) * np.sqrt(252.0) if std > 1e-12 else 0.0
        ann_ret_bps = mean_ret * 252.0 * 10_000.0

        return EpisodeSummary(
            generator_name=gen_name,
            seed=seed,
            sharpe=float(sharpe),
            annualized_return_bps=float(ann_ret_bps),
            total_days=total_days,
            violation_days=violation_days,
        )
