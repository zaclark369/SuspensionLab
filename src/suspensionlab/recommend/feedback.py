"""Nudge damper suggestions from what the rider said about past runs.

The run log already stores a feedback tag per run. This turns a pile of those
into a small offset applied to the damper heuristic, so a rider who keeps
reporting "harsh" stops being handed the same clicks every time.

Deliberately blunt: tag counts, averaged, clamped. It is not a model of
anything — the underlying damper suggestion is already a heuristic (see
engine.py), and pretending to learn precisely from a handful of subjective
notes would be false precision. It moves the starting bracket, nothing more.

Offsets are deltas to the fraction-open value (0 = closed, 1 = open), so
opening compression is positive and slowing rebound is negative.
"""
from __future__ import annotations

from dataclasses import dataclass

# How far a single unanimous tag can move things. Small on purpose: one bad
# run shouldn't rewrite the setup.
TAG_DELTAS: dict[str, dict[str, float]] = {
    # Too much damping for the terrain -> open compression up.
    "harsh": {"compression": +0.06},
    # Not enough support, wallowing through the mid-stroke -> firm up
    # compression and slow rebound slightly.
    "wallowy": {"compression": -0.06, "rebound": -0.03},
    # Pitching forward over the front -> slow rebound to stop it springing
    # back into the next hit.
    "OTB-y": {"rebound": -0.05},
    # Confirms the current setting. Counted, but moves nothing.
    "balanced": {},
}

# Total movement cap, so twenty "harsh" runs can't drive an adjuster to fully
# open. The rider should re-tune the spring at that point, not the damper.
MAX_OFFSET = 0.15


@dataclass
class DamperOffsets:
    compression: float = 0.0
    rebound: float = 0.0
    runs_used: int = 0
    tag_counts: dict[str, int] | None = None

    @property
    def is_zero(self) -> bool:
        return self.compression == 0.0 and self.rebound == 0.0

    def describe(self) -> str:
        counts = ", ".join(f"{n}x {t}" for t, n in
                           sorted((self.tag_counts or {}).items()))
        parts = []
        if self.compression:
            parts.append(f"compression {self.compression:+.2f}")
        if self.rebound:
            parts.append(f"rebound {self.rebound:+.2f}")
        moved = " and ".join(parts) if parts else "no change"
        return (f"Adjusted from {self.runs_used} logged run"
                f"{'s' if self.runs_used != 1 else ''} ({counts}): {moved}.")


def offsets_from_runs(runs) -> DamperOffsets:
    """Average the tag effects over runs that carry a recognised tag.

    `runs` is any iterable of dicts with a `tags` list — the run-log row shape.
    """
    counts: dict[str, int] = {}
    totals = {"compression": 0.0, "rebound": 0.0}
    scored = 0

    for run in runs:
        tags = [t for t in (run.get("tags") or []) if t in TAG_DELTAS]
        if not tags:
            continue
        scored += 1
        for tag in tags:
            counts[tag] = counts.get(tag, 0) + 1
            for axis, delta in TAG_DELTAS[tag].items():
                totals[axis] += delta

    if not scored:
        return DamperOffsets()

    clamp = lambda v: max(-MAX_OFFSET, min(MAX_OFFSET, v / scored))  # noqa: E731
    return DamperOffsets(compression=round(clamp(totals["compression"]), 3),
                         rebound=round(clamp(totals["rebound"]), 3),
                         runs_used=scored, tag_counts=counts)
