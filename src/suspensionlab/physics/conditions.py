"""What to pump in the garage so an air spring is right on the trail.

The solver's pressure is a gauge reading on the trail, and spring force
depends on that gauge reading (inside minus outside pressure). Pumping
happens somewhere else: a garage at another temperature and elevation.

The chamber is sealed between the two, so the absolute pressure scales with
absolute temperature (Gay-Lussac), while the gauge reads against whatever
the outside air is at each elevation. Both readings are taken topped out, so
the volume is the same.

Not modelled: heat the damper puts into the air over a long run. It firms
the spring while hot and goes away when it cools, and predicting it would
need the descent, speed and airflow.
"""
from __future__ import annotations

from ..models.springs import ATM_PA, PSI_TO_PA

ZERO_C_K = 273.15


def ambient_pa(elevation_m: float) -> float:
    """Standard-atmosphere air pressure at an elevation (valid to ~11 km)."""
    return ATM_PA * (1 - 2.25577e-5 * elevation_m) ** 5.25588


def garage_psi(trail_psi: float, *, garage_temp_c: float, trail_temp_c: float,
               garage_elev_m: float = 0.0, trail_elev_m: float = 0.0) -> float:
    """Gauge pressure to pump at the garage for `trail_psi` on the trail."""
    trail_abs = trail_psi * PSI_TO_PA + ambient_pa(trail_elev_m)
    garage_abs = trail_abs * (garage_temp_c + ZERO_C_K) / (trail_temp_c + ZERO_C_K)
    return (garage_abs - ambient_pa(garage_elev_m)) / PSI_TO_PA
