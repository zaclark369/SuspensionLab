"""Convert a CLI YAML config into the API's SetupRequest shape.

The two formats diverged: YAML is authored by hand (presets, `avg` +
`progression_pct` leverage, a `targets` block), while the API takes explicit
numbers. This bridges them so the example bikes can be loaded into the Garage
instead of being CLI-only.
"""
from __future__ import annotations

from dataclasses import asdict

from .cli import load_config
from .models.springs import AirSpring


def _spring_dict(spring) -> dict:
    """AirSpring/CoilSpring -> the matching AirIn/CoilIn payload."""
    d = asdict(spring)
    if isinstance(spring, AirSpring):
        return d
    # CoilSpring: drop nothing, its fields already match CoilIn.
    return d


def config_to_request(path: str, *, name: str | None = None) -> dict:
    """Read a YAML config and return a SetupRequest-shaped dict."""
    bike, rider, fork, shock, targets, dampers = load_config(path)

    lc = bike.leverage
    return {
        "bike": {
            "name": name or bike.name,
            "wheelbase_mm": bike.wheelbase_mm,
            "chainstay_mm": bike.chainstay_mm,
            "bb_height_mm": bike.bb_height_mm,
            "head_angle_deg": bike.head_angle_deg,
            "front_travel_mm": bike.front_travel_mm,
            "rear_travel_mm": bike.rear_travel_mm,
            "shock_stroke_mm": bike.shock_stroke_mm,
            "bike_mass_kg": bike.bike_mass_kg,
            # Emit sample points rather than avg/progression: exact for both
            # linear and points-based curves, and the API accepts either.
            "leverage": {
                "points": [[float(t), float(r)] for t, r in
                           zip(lc.wheel_travel_mm, lc.leverage_ratio,
                               strict=True)],
                "progression_pct": lc.progression_pct,
            },
        },
        "rider": {
            "name": rider.name,
            "mass_kg": rider.mass_kg,
            "height_mm": rider.height_mm,
            "cog_height_mm": rider.cog_height_mm,
            "neutral_bias": rider.neutral_bias,
            "forward_bias": rider.forward_bias,
            "back_bias": rider.back_bias,
        },
        "fork_spring": _spring_dict(fork),
        "shock_spring": _spring_dict(shock),
        "gradient_pct": targets.get("gradient_pct", 30),
        "front_sag_pct": targets.get("front_sag_pct", 20),
        "rear_sag_pct": targets.get("rear_sag_pct", 30),
        "fork_damper": dampers.get("fork"),
        "shock_damper": dampers.get("shock"),
    }
