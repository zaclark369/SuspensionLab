"""Solve spring settings for target sag / ride height and F/R balance."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..models.springs import AirSpring, CoilSpring
from .skew import wheel_loads


@dataclass
class SetupTargets:
    gradient_pct: float = 30.0        # DH default, use ~5-10 for trail/XC
    front_sag_pct: float = 20.0       # of fork travel
    rear_sag_pct: float = 30.0        # of WHEEL travel
    rider_bias: float | None = None   # measured mean bias from vision pipeline


@dataclass
class SolvedSetup:
    front_pressure_psi: float | None
    rear_pressure_psi: float | None
    rear_coil_lbin: float | None
    front_load_n: float
    rear_load_n: float
    front_sag_mm: float
    rear_sag_mm: float
    rear_shock_stroke_at_sag_mm: float
    notes: list


def _solve_air_pressure(spring: AirSpring, target_stroke: float,
                        target_force: float) -> float:
    """Find pressure so force_at(target_stroke) == target_force."""
    lo, hi = 20.0, 700.0
    for _ in range(60):
        mid = (lo + hi) / 2
        f = float(spring.with_pressure(mid).force_at(target_stroke))
        if f < target_force:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 1)


def solve(bike, rider, fork_spring: AirSpring,
          shock_spring: AirSpring | CoilSpring,
          targets: SetupTargets) -> SolvedSetup:
    notes = []
    # Springs are solved from STATIC SAG ON LEVEL GROUND — that's how sag is
    # actually measured, and it's what real-world spring rates match. Solving
    # under gradient-tilted loads under-specifies the rear spring badly
    # (a descent shifts load off the rear wheel): validated against two known
    # coil setups, where the tilted solve read 32-42% low and the level solve
    # lands within a few percent. `gradient_pct` still drives the reported
    # descending load balance below.
    sag_loads = wheel_loads(bike, rider, 0.0, targets.rider_bias)
    loads = wheel_loads(bike, rider, targets.gradient_pct, targets.rider_bias)

    # ---- Fork ----
    # Fork is roughly 1:1 wheel-to-stroke; account for head angle: axial
    # spring force supports the wheel load component along the steerer.
    ha = np.radians(bike.head_angle_deg)
    front_sag_mm = targets.front_sag_pct / 100.0 * bike.front_travel_mm
    fork_axial_load = sag_loads.front_load_n / np.sin(ha)  # sin(HA) ~ cos from vertical
    front_psi = _solve_air_pressure(fork_spring, front_sag_mm, fork_axial_load)

    # ---- Rear ----
    rear_sag_wheel_mm = targets.rear_sag_pct / 100.0 * bike.rear_travel_mm
    stroke_at_sag = bike.leverage.shock_stroke_at(rear_sag_wheel_mm)
    lr_at_sag = float(bike.leverage.lr_at(rear_sag_wheel_mm))
    shock_force_needed = sag_loads.rear_load_n * lr_at_sag

    rear_psi = None
    rear_coil = None
    if isinstance(shock_spring, AirSpring):
        rear_psi = _solve_air_pressure(shock_spring, stroke_at_sag,
                                       shock_force_needed)
    else:
        rate = shock_force_needed / (stroke_at_sag + shock_spring.preload_mm)
        rear_coil = round(CoilSpring.nmm_to_lbin(rate) / 25) * 25  # nearest 25 lb/in
        notes.append(f"Nearest stock coil rate: {rear_coil} lb/in "
                     f"(exact: {CoilSpring.nmm_to_lbin(rate):.0f})")

    notes.append(f"Springs solved from static sag on level ground "
                 f"({sag_loads.front_fraction*100:.1f}% / "
                 f"{sag_loads.rear_fraction*100:.1f}% F/R).")
    notes.append(f"F/R load split on {targets.gradient_pct:.0f}% gradient: "
                 f"{loads.front_fraction*100:.1f}% / {loads.rear_fraction*100:.1f}%")

    return SolvedSetup(
        front_pressure_psi=front_psi,
        rear_pressure_psi=rear_psi,
        rear_coil_lbin=rear_coil,
        front_load_n=loads.front_load_n,
        rear_load_n=loads.rear_load_n,
        front_sag_mm=round(front_sag_mm, 1),
        rear_sag_mm=round(rear_sag_wheel_mm, 1),
        rear_shock_stroke_at_sag_mm=round(stroke_at_sag, 1),
        notes=notes,
    )
