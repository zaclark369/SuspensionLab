"""Starting-point frame data for common bikes.

The second kind of data we ship, and for the same reason as the token volumes
in `springs_presets.py`: geometry, travel and shock stroke are published
specifications, not guesses. That's the line — a piston area is a per-unit
estimate wearing a product name, whereas a wheelbase is a number the brand
prints on its own geometry chart.

One exception, flagged per entry: leverage progression isn't on a spec page,
so `progression_source` says whether it came from a manufacturer curve or
somebody's estimate. Show it, don't bury it.

Frame data only. Forks, shocks and clicks stay user-entered.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

LIBRARY_PATH = Path(__file__).resolve().parent.parent / "data" / "bike_library.yaml"


@lru_cache(maxsize=1)
def load_library() -> list[dict]:
    """Every library entry, plus the derived average leverage ratio.

    `avg_lr` isn't stored because it isn't independent: travel divided by
    stroke IS the average leverage ratio, so storing it invites the two
    disagreeing.
    """
    entries = yaml.safe_load(LIBRARY_PATH.read_text(encoding="utf-8")) or []
    for e in entries:
        e["avg_lr"] = round(e["rear_travel_mm"] / e["shock_stroke_mm"], 3)
    return entries
