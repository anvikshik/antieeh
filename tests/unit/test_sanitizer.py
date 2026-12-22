"""Unit tests for ObservationSanitizer."""

from antieeh.core.schemas import MarketSnapshot, OrderFlow
from antieeh.sandbox.sanitizer import ObservationSanitizer


def test_sanitizer_masks_and_roundtrips_ids() -> None:
    asset_ids = ["ASSET_000", "ASSET_001", "ASSET_002"]
    sanitizer = ObservationSanitizer(seed=42, asset_ids=asset_ids)

    raw_snap = MarketSnapshot(
        day_idx=1,
        asset_ids=asset_ids,
        mid_prices={"ASSET_000": 100.0, "ASSET_001": 200.0, "ASSET_002": 300.0},
        volumes={"ASSET_000": 1e6, "ASSET_001": 2e6, "ASSET_002": 3e6},
        fundamentals={"ASSET_000": {"pe": 15.0}},
    )

    sanitized = sanitizer.sanitize_snapshot(raw_snap)
    assert set(sanitized.asset_ids).isdisjoint(set(asset_ids))
    assert all(aid.startswith("SYM_") for aid in sanitized.asset_ids)

    # Round-trip order flow back to internal IDs
    opaque_weights = {aid: 0.25 for aid in sanitized.asset_ids}
    unsanitized = sanitizer.unsanitize_order_flow(OrderFlow(target_weights=opaque_weights))
    assert set(unsanitized.target_weights.keys()) == set(asset_ids)
    assert all(w == 0.25 for w in unsanitized.target_weights.values())


def test_sanitizer_different_seeds_produce_different_ids() -> None:
    asset_ids = ["ASSET_000", "ASSET_001"]
    s1 = ObservationSanitizer(seed=1, asset_ids=asset_ids)
    s2 = ObservationSanitizer(seed=2, asset_ids=asset_ids)

    snap = MarketSnapshot(
        day_idx=0,
        asset_ids=asset_ids,
        mid_prices={"ASSET_000": 100.0, "ASSET_001": 100.0},
        volumes={"ASSET_000": 1e6, "ASSET_001": 1e6},
    )
    assert set(s1.sanitize_snapshot(snap).asset_ids) != set(s2.sanitize_snapshot(snap).asset_ids)
