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
