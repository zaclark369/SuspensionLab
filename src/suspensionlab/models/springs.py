"""Spring force models: air (with volume spacers) and coil."""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

PSI_TO_PA = 6894.757
ATM_PA = 101325.0


@dataclass
class AirSpring:
    """Single positive air chamber model with polytropic compression.

    Simplified but captures the behaviour that matters for setup:
    pressure, effective piston area, chamber volume, and volume spacers.
    Negative spring is approximated by a force offset near top-out.
    """

    piston_area_mm2: float          # effective area of the air piston
    chamber_volume_cc: float        # volume at full extension, zero spacers
    stroke_mm: float
    pressure_psi: float
    spacer_volume_cc: float = 0.0   # total volume of installed spacers
    polytropic_n: float = 1.25      # between isothermal (1.0) and adiabatic (1.4)
    negative_spring_n: float = 150.0  # top-out force reduction (N), crude
    # Real, measurable token size for this product. When known, spacer
    # recommendations are rounded to whole tokens instead of arbitrary cc.
    token_cc: float | None = None
    max_tokens: int | None = None

    def tokens_for_cc(self, cc: float) -> int | None:
        """Whole tokens closest to `cc`, clamped to what the part accepts."""
        if not self.token_cc:
            return None
        n = round(cc / self.token_cc)
        return min(n, self.max_tokens) if self.max_tokens is not None else n

    @property
    def effective_volume_cc(self) -> float:
        return self.chamber_volume_cc - self.spacer_volume_cc

    def force_at(self, stroke_mm: float | np.ndarray) -> np.ndarray:
        """Spring force (N) at given shock/fork stroke."""
        x = np.asarray(stroke_mm, dtype=float)
        v0 = self.effective_volume_cc * 1000.0            # mm^3
        dv = self.piston_area_mm2 * x                     # mm^3
        p0 = self.pressure_psi * PSI_TO_PA + ATM_PA       # absolute Pa
        p = p0 * (v0 / np.clip(v0 - dv, 1e-6, None)) ** self.polytropic_n
        f = (p - ATM_PA) * self.piston_area_mm2 * 1e-6    # N
        # crude negative-spring: fades out over first 15% of stroke
        neg = self.negative_spring_n * np.clip(1 - x / (0.15 * self.stroke_mm), 0, 1)
        return f - neg

    def stroke_at_force(self, force_n: float) -> float:
        xs = np.linspace(0, self.stroke_mm * 0.98, 500)
        fs = self.force_at(xs)
        return float(np.interp(force_n, fs, xs))

    # `replace` rather than positional rebuilds, so new fields can't be
    # silently dropped here.
    def with_pressure(self, psi: float) -> AirSpring:
        return replace(self, pressure_psi=psi)

    def with_spacers(self, cc: float) -> AirSpring:
        return replace(self, spacer_volume_cc=cc)


@dataclass
class CoilSpring:
    rate_n_per_mm: float   # e.g. 450 lb/in ≈ 78.8 N/mm
    stroke_mm: float
    # Spring compression at shock top-out. Defaults to 0: coil collars are
    # normally run just snug (enough to stop rattle), and rate selection is
    # conventionally done straight off the sag stroke. Counting 2mm of preload
    # as extra sag travel read ~10% low against known coil setups.
    preload_mm: float = 0.0

    @staticmethod
    def lbin_to_nmm(lb_in: float) -> float:
        return lb_in * 0.175127

    @staticmethod
    def nmm_to_lbin(n_mm: float) -> float:
        return n_mm / 0.175127

    def force_at(self, stroke_mm: float | np.ndarray) -> np.ndarray:
        x = np.asarray(stroke_mm, dtype=float)
        return self.rate_n_per_mm * (x + self.preload_mm)

    def stroke_at_force(self, force_n: float) -> float:
        return max(force_n / self.rate_n_per_mm - self.preload_mm, 0.0)
