"""Unit tests for Gen A (FactorGARCH), Gen B (AgentRegime), and DomainRandomizer."""

from antieeh.core.schemas import OrderFlow
from antieeh.generators import (
    AgentRegimeGenerator,
    DomainRandomizer,
    FactorGARCHGenerator,
    MarketGenerator,
    RegimeConfig,
)


def test_generators_implement_protocol() -> None:
    assert isinstance(FactorGARCHGenerator(), MarketGenerator)
    assert isinstance(AgentRegimeGenerator(), MarketGenerator)
    assert isinstance(DomainRandomizer(FactorGARCHGenerator()), MarketGenerator)


def test_gen_a_and_gen_b_determinism() -> None:
    cfg = RegimeConfig(num_assets=15, episode_length=20)
    for cls in (FactorGARCHGenerator, AgentRegimeGenerator):
        g1, g2 = cls(), cls()
        assert g1.reset(7, cfg) == g2.reset(7, cfg)
        for _ in range(5):
            assert g1.step(OrderFlow()) == g2.step(OrderFlow())


def test_domain_randomizer_wraps_cleanly() -> None:
    cfg = RegimeConfig(num_assets=10, episode_length=15)
    wrapped = DomainRandomizer(FactorGARCHGenerator())
    snap0 = wrapped.reset(seed=99, config=cfg)
    snap1 = wrapped.step(OrderFlow())
    assert snap0.day_idx == 0
    assert snap1.day_idx == 1
    assert len(snap1.mid_prices) == 10
