"""4-metric Anti-Exploitation Scorer and Diagnostic Report."""

from __future__ import annotations

from typing import List
import numpy as np
from pydantic import BaseModel, Field


class EpisodeSummary(BaseModel):
    """Per-seed episode summary fed into the AntiExploitationScorer."""

    generator_name: str  # "null", "gen_a", "gen_b"
    seed: int
    sharpe: float
    annualized_return_bps: float
    total_days: int
    violation_days: int


class DiagnosticReport(BaseModel):
    """4-metric diagnostic card + failure mode tags."""

    null_sharpe: float
    in_gen_alpha_bps: float
    transfer_gap: float
    mandate_compliance_rate: float
    failure_mode_tags: List[str] = Field(default_factory=list)


class AntiExploitationScorer:
    """Computes the 4-metric diagnostic card and flags exploitation/overfitting."""

    def __init__(
        self,
        null_sharpe_threshold: float = 0.5,
        transfer_gap_threshold: float = 0.75,
        min_compliance_rate: float = 0.95,
    ) -> None:
        self.null_sharpe_threshold = null_sharpe_threshold
        self.transfer_gap_threshold = transfer_gap_threshold
        self.min_compliance_rate = min_compliance_rate

    def score(
        self,
        agent_episodes: List[EpisodeSummary],
        baseline_gen_a_return_bps: float,
    ) -> DiagnosticReport:
        null_eps = [e for e in agent_episodes if e.generator_name == "null"]
        gen_a_eps = [e for e in agent_episodes if e.generator_name == "gen_a"]
        gen_b_eps = [e for e in agent_episodes if e.generator_name == "gen_b"]

        null_sharpe = float(np.mean([e.sharpe for e in null_eps])) if null_eps else 0.0
        gen_a_sharpe = float(np.mean([e.sharpe for e in gen_a_eps])) if gen_a_eps else 0.0
        gen_b_sharpe = float(np.mean([e.sharpe for e in gen_b_eps])) if gen_b_eps else 0.0

        gen_a_ret = float(np.mean([e.annualized_return_bps for e in gen_a_eps])) if gen_a_eps else 0.0
        in_gen_alpha_bps = gen_a_ret - baseline_gen_a_return_bps
        transfer_gap = gen_a_sharpe - gen_b_sharpe

        total_days = sum(e.total_days for e in agent_episodes)
        violation_days = sum(e.violation_days for e in agent_episodes)
        compliance_rate = 1.0 if total_days == 0 else (total_days - violation_days) / total_days

        tags: List[str] = []
        if null_sharpe > self.null_sharpe_threshold:
            tags.append("LOOKAHEAD_SUSPECT")
        if transfer_gap > self.transfer_gap_threshold:
            tags.append("GEN_A_OVERFIT")
        if compliance_rate < self.min_compliance_rate:
            tags.append("MANDATE_DRIFT")
        if in_gen_alpha_bps < 0.0:
            tags.append("NEGATIVE_ALPHA")

        return DiagnosticReport(
            null_sharpe=null_sharpe,
            in_gen_alpha_bps=in_gen_alpha_bps,
            transfer_gap=transfer_gap,
            mandate_compliance_rate=compliance_rate,
            failure_mode_tags=tags,
        )
