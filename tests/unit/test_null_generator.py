"""Unit tests for NullGenerator."""

import pytest

from antieeh.core.schemas import OrderFlow
from antieeh.generators.base import MarketGenerator, RegimeConfig
from antieeh.generators.null import NullGenerator


def test_null_generator_implements_protocol() -> None:
    gen = NullGenerator()
    assert isinstance(gen, MarketGenerator)


def test_null_generator_determinism() -> None:
    cfg = RegimeConfig(num_assets=10, episode_length=20)
    g1 = NullGenerator()
    g2 = NullGenerator()

    s1_0 = g1.reset(seed=42, config=cfg)
    s2_0 = g2.reset(seed=42, config=cfg)
    assert s1_0 == s2_0

    for _ in range(5):
        s1 = g1.step(OrderFlow())
        s2 = g2.step(OrderFlow())
        assert s1 == s2


def test_null_generator_different_seeds_diverge() -> None:
    cfg = RegimeConfig(num_assets=10, episode_length=20)
    g1 = NullGenerator()
    g2 = NullGenerator()

    g1.reset(seed=1, config=cfg)
    g2.reset(seed=2, config=cfg)

    s1 = g1.step(OrderFlow())
    s2 = g2.step(OrderFlow())
    assert s1.mid_prices != s2.mid_prices


def test_null_generator_step_before_reset_raises() -> None:
    gen = NullGenerator()
    with pytest.raises(RuntimeError):
        gen.step(OrderFlow())
