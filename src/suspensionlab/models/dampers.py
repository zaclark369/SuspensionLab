"""Damper adjuster ranges.

Click counts are entered by the rider, counted on their own damper (fully
closed -> fully open), because they vary by model year and unit. Nothing is
shipped: a table of guesses under a product name reads as authoritative when
it isn't.

A None adjuster means that circuit has no external adjustment; the
recommendation collapses into the nearest available one.
Convention: clicks are counted FROM FULLY CLOSED.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass
class DamperSpec:
    name: str
    hsc: int | None = None
    lsc: int | None = None
    hsr: int | None = None
    lsr: int | None = None


def suggestion_to_clicks(suggestion, fork: DamperSpec,
                         shock: DamperSpec) -> dict:
    """Map fraction-open suggestions onto real adjusters.

    Where a damper lacks a high-speed adjuster, the HS and LS fractions
    are blended into the single available circuit (weighted toward LS,
    which dominates most riding).
    """
    out = {}

    def resolve(prefix: str, spec: DamperSpec):
        hs = getattr(suggestion, f"{prefix}_hsc"), spec.hsc
        ls = getattr(suggestion, f"{prefix}_lsc"), spec.lsc
        hr = getattr(suggestion, f"{prefix}_hsr"), spec.hsr
        lr = getattr(suggestion, f"{prefix}_lsr"), spec.lsr

        def clicks(frac, n):
            return round(frac * n)

        # compression
        if hs[1] is not None:
            out[f"{prefix}_hsc"] = f"{clicks(*hs)}/{hs[1]} from closed"
        if ls[1] is not None:
            frac = ls[0] if hs[1] is not None else 0.35 * hs[0] + 0.65 * ls[0]
            out[f"{prefix}_lsc"] = f"{clicks(frac, ls[1])}/{ls[1]} from closed"
            if hs[1] is None:
                out[f"{prefix}_lsc"] += "  (blended: no HSC adjuster)"
        # rebound
        if hr[1] is not None:
            out[f"{prefix}_hsr"] = f"{clicks(*hr)}/{hr[1]} from closed"
        if lr[1] is not None:
            frac = lr[0] if hr[1] is not None else 0.35 * hr[0] + 0.65 * lr[0]
            out[f"{prefix}_lsr"] = f"{clicks(frac, lr[1])}/{lr[1]} from closed"
            if hr[1] is None:
                out[f"{prefix}_lsr"] += "  (blended: no HSR adjuster)"

    resolve("fork", fork)
    resolve("shock", shock)
    return out


# Assumed change in rebound damping force per click. Real adjusters differ
# and aren't linear across their range; this only sizes small nudges away
# from a setting the rider already likes.
CLICK_STEP = 1.07


def rebound_from_reference(ref_clicks: int, *, load_ratio: float = 1.0,
                           ref_temp_c: float = 20.0,
                           trail_temp_c: float | None = None,
                           max_clicks: int | None = None) -> tuple[int, list[str]]:
    """Rebound clicks from closed, nudged from the rider's feels-right setting.

    load_ratio is the load on this end now over the load when the reference
    was set. At fixed sag the spring rate scales with load, so the damping
    that gives the same feel scales roughly linearly with it: more load means
    closing the adjuster. The nudge is only applied once it rounds to a
    whole click.

    trail_temp_c applies a cold-oil rule taken from rider habit: open one
    click per 15 °C colder than the reference, at most two.
    """
    clicks, notes = ref_clicks, []
    closer = round(math.log(load_ratio) / math.log(CLICK_STEP))
    if closer:
        clicks -= closer
        notes.append(
            f"{abs(closer)} click{'s' if abs(closer) != 1 else ''} "
            f"{'closed' if closer > 0 else 'open'} for "
            f"{(load_ratio - 1) * 100:+.0f}% load on this end "
            f"(assumes ~{(CLICK_STEP - 1) * 100:.0f}% damping per click)")
    if trail_temp_c is not None:
        faster = max(0, min(2, math.floor((ref_temp_c - trail_temp_c) / 15)))
        if faster:
            clicks += faster
            notes.append(f"{faster} click{'s' if faster != 1 else ''} open "
                         f"for cold oil at {trail_temp_c:.0f} °C "
                         "(cold-oil heuristic, from rider habit)")
    hi = max_clicks if max_clicks is not None else clicks
    return max(0, min(clicks, hi)), notes
