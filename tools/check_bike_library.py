#!/usr/bin/env python3
"""Sanity-check the shipped bike library.

The library is typed in by hand from geometry charts, so the realistic failure
is a transposed digit, not a bad schema — a 56mm stroke entered as 65 gives a
plausible-looking config that solves to the wrong pressure. The range checks
below are wide enough to pass any real bike and narrow enough to catch that.

Run:  python tools/check_bike_library.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

LIBRARY = (Path(__file__).resolve().parent.parent
           / "src" / "suspensionlab" / "data" / "bike_library.yaml")

REQUIRED = ("slug", "name", "brand", "years", "size", "wheelbase_mm",
            "chainstay_mm", "bb_height_mm", "head_angle_deg",
            "front_travel_mm", "rear_travel_mm", "shock_stroke_mm",
            "suspension_type", "progression_pct",
            "progression_source", "source")

# Where a progression figure came from. "estimate"/"default" are honest
# placeholders; the UI says so rather than passing them off as published.
PROGRESSION_SOURCES = {"manufacturer", "linkage", "measured", "estimate", "default"}

# (field, low, high) — inclusive, deliberately generous.
RANGES = (
    ("wheelbase_mm", 1050, 1400),
    ("chainstay_mm", 400, 500),
    ("bb_height_mm", 290, 380),
    ("head_angle_deg", 60, 70),
    ("front_travel_mm", 80, 220),
    ("rear_travel_mm", 80, 220),
    ("shock_stroke_mm", 30, 85),
    ("bike_mass_kg", 9, 26),
    ("progression_pct", 0, 45),
)


def check(entries: list[dict]) -> list[str]:
    problems, seen = [], set()
    for i, e in enumerate(entries):
        who = e.get("slug") or f"entry {i}"
        for field in REQUIRED:
            if e.get(field) is None:
                problems.append(f"{who}: missing {field}")
        if e.get("slug") in seen:
            problems.append(f"{who}: duplicate slug")
        seen.add(e.get("slug"))

        for field, lo, hi in RANGES:
            v = e.get(field)
            if isinstance(v, (int, float)) and not lo <= v <= hi:
                problems.append(f"{who}: {field}={v} outside {lo}-{hi}")

        # Average leverage ratio is travel/stroke. Outside this band one of
        # the two is wrong — no production trail bike sits there.
        travel, stroke = e.get("rear_travel_mm"), e.get("shock_stroke_mm")
        if isinstance(travel, (int, float)) and isinstance(stroke, (int, float)) and stroke:
            avg = travel / stroke
            if not 2.0 <= avg <= 3.5:
                problems.append(
                    f"{who}: {travel}/{stroke} gives average leverage {avg:.2f}, "
                    "expected 2.0-3.5 — check the stroke")

        if e.get("chainstay_mm") and e.get("wheelbase_mm") and \
                e["chainstay_mm"] >= e["wheelbase_mm"]:
            problems.append(f"{who}: chainstay is not shorter than wheelbase")

        src = e.get("progression_source")
        if src is not None and src not in PROGRESSION_SOURCES:
            problems.append(f"{who}: progression_source={src!r} not in {sorted(PROGRESSION_SOURCES)}")

        if not str(e.get("source", "")).startswith("http"):
            problems.append(f"{who}: source must be a URL, so the numbers can be checked")

        years = e.get("years")
        if not (isinstance(years, list) and len(years) == 2 and years[0] <= years[1]):
            problems.append(f"{who}: years must be [first, last]")
    return problems


def demo() -> None:
    """Self-check: the guards actually fire on a broken entry."""
    good = yaml.safe_load(LIBRARY.read_text(encoding="utf-8"))
    assert check(good) == [], check(good)

    bad_p = check([dict(good[0], slug="broken", shock_stroke_mm=45)])  # avg 3.78
    assert any("average leverage" in p for p in bad_p), bad_p
    bad = [dict(good[0]), dict(good[0])]
    assert any("duplicate slug" in p for p in check(bad))
    bad = [{k: v for k, v in good[0].items() if k != "source"}]
    assert any("missing source" in p for p in check(bad))
    print("self-check ok")


def main() -> int:
    if "--demo" in sys.argv:
        demo()
        return 0
    entries = yaml.safe_load(LIBRARY.read_text(encoding="utf-8")) or []
    problems = check(entries)
    for p in problems:
        print(p)
    print(f"{len(entries)} bikes, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
