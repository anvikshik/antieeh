"""Zero-leakage observation sanitizer for the Agent Sandbox."""

from __future__ import annotations

import hashlib
from typing import Dict, List
import numpy as np

from antieeh.core.schemas import MarketSnapshot, OrderFlow


class ObservationSanitizer:
    """Strips persistent ticker identities by hashing and shuffling IDs per episode."""

    def __init__(self, seed: int, asset_ids: List[str]) -> None:
        rng = np.random.default_rng(seed)
        shuffled = list(asset_ids)
        rng.shuffle(shuffled)

        self._to_opaque: Dict[str, str] = {}
        self._to_internal: Dict[str, str] = {}

        for aid in shuffled:
            digest = hashlib.sha256(f"{seed}:{aid}".encode("utf-8")).hexdigest()[:8].upper()
            opaque_id = f"SYM_{digest}"
            self._to_opaque[aid] = opaque_id
            self._to_internal[opaque_id] = aid

        self._opaque_order: List[str] = [self._to_opaque[aid] for aid in shuffled]

    def sanitize_snapshot(self, snapshot: MarketSnapshot) -> MarketSnapshot:
        """Return a point-in-time snapshot with opaque, shuffled asset IDs."""
        return MarketSnapshot(
            day_idx=snapshot.day_idx,
            asset_ids=list(self._opaque_order),
            mid_prices={
                self._to_opaque[k]: v
                for k, v in snapshot.mid_prices.items()
                if k in self._to_opaque
            },
            volumes={
                self._to_opaque[k]: v
                for k, v in snapshot.volumes.items()
                if k in self._to_opaque
            },
            fundamentals={
                self._to_opaque[k]: dict(v)
                for k, v in snapshot.fundamentals.items()
                if k in self._to_opaque
            },
        )

    def unsanitize_order_flow(self, order_flow: OrderFlow) -> OrderFlow:
        """Map agent target weights from opaque IDs back to internal ticker IDs."""
        return OrderFlow(
            target_weights={
                self._to_internal[k]: v
                for k, v in order_flow.target_weights.items()
                if k in self._to_internal
            }
        )
