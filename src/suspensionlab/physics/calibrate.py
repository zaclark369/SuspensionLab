"""Fit air-spring piston area to a pressure that's known to work.

The piston areas in `springs_presets.py` are reverse-fitted estimates, not
factory numbers — they're the biggest source of error in the pressure output.
If you know a pressure that works for you on a given bike, this inverts the
solver to find the `piston_area_mm2` that reproduces it, turning any real
setup into a calibration point.

Pressure scales roughly inversely with area, so the search is a plain
bisection over area using the existing `solve()` — no new physics.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

from ..models.springs import AirSpring
from .solver import SetupTargets, solve

# Physically plausible bounds for MTB air pistons (mm^2).
AREA_MIN, AREA_MAX = 200.0, 3000.0


@dataclass
class Calibration:
    end: str                  # "fork" or "shock"
    known_pressure_psi: float
    current_area_mm2: float
    calibrated_area_mm2: float
    pressure_before_psi: float

    @property
    def area_change_pct(self) -> float:
        return (self.calibrated_area_mm2 / self.current_area_mm2 - 1.0) * 100.0


def _pressure_with_area(bike, rider, fork: AirSpring, shock, targets,
                        end: str, area: float) -> float | None:
    """Model pressure for `end` when that end's piston area is `area`."""
    if end == "fork":
        setup = solve(bike, rider, replace(fork, piston_area_mm2=area), shock,
                      targets)
        return setup.front_pressure_psi
    setup = solve(bike, rider, fork, replace(shock, piston_area_mm2=area),
                  targets)
    return setup.rear_pressure_psi


def calibrate_piston_area(bike, rider, fork_spring: AirSpring,
                          shock_spring, targets: SetupTargets,
                          known_pressure_psi: float,
                          end: str = "shock") -> Calibration:
    """Find the piston area that makes the model output `known_pressure_psi`.

    `end` is "fork" or "shock". Raises ValueError for a coil rear (nothing to
    calibrate) or a pressure unreachable within the area bounds.
    """
    if end not in ("fork", "shock"):
        raise ValueError(f"end must be 'fork' or 'shock', got {end!r}")
    spring = fork_spring if end == "fork" else shock_spring
    if not isinstance(spring, AirSpring):
        raise ValueError(f"{end} is not an air spring — nothing to calibrate")

    current = spring.piston_area_mm2
    before = _pressure_with_area(bike, rider, fork_spring, shock_spring,
                                 targets, end, current)

    # Pressure falls as area grows, so bisect on that monotonic relationship.
    lo, hi = AREA_MIN, AREA_MAX
    p_lo = _pressure_with_area(bike, rider, fork_spring, shock_spring, targets,
                               end, lo)
    p_hi = _pressure_with_area(bike, rider, fork_spring, shock_spring, targets,
                               end, hi)
    if not (p_hi <= known_pressure_psi <= p_lo):
        raise ValueError(
            f"{known_pressure_psi} psi is outside the reachable range "
            f"({p_hi:.0f}-{p_lo:.0f} psi) for this setup — check the rider "
            "mass, sag target and stroke first.")

    for _ in range(60):
        mid = (lo + hi) / 2
        if _pressure_with_area(bike, rider, fork_spring, shock_spring, targets,
                               end, mid) > known_pressure_psi:
            lo = mid
        else:
            hi = mid

    return Calibration(
        end=end,
        known_pressure_psi=known_pressure_psi,
        current_area_mm2=current,
        calibrated_area_mm2=round((lo + hi) / 2, 1),
        pressure_before_psi=before,
    )
