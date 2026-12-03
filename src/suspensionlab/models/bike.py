"""Bike geometry and kinematics models."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class LeverageCurve:
    """Rear suspension leverage ratio as a function of wheel travel.

    Leverage ratio (LR) = wheel travel rate / shock stroke rate.
    Defined by sample points (wheel_travel_mm, leverage_ratio) — grab these
    from Linkage Design plots or the manufacturer's kinematics sheet.
    """

    wheel_travel_mm: np.ndarray  # ascending, 0 .. max travel
    leverage_ratio: np.ndarray

    def __post_init__(self):
        self.wheel_travel_mm = np.asarray(self.wheel_travel_mm, dtype=float)
        self.leverage_ratio = np.asarray(self.leverage_ratio, dtype=float)
        if self.wheel_travel_mm.shape != self.leverage_ratio.shape:
            raise ValueError("travel and leverage arrays must match in length")

    def lr_at(self, wheel_travel: float | np.ndarray) -> np.ndarray:
        return np.interp(wheel_travel, self.wheel_travel_mm, self.leverage_ratio)

    def shock_stroke_at(self, wheel_travel: float) -> float:
        """Integrate 1/LR over wheel travel to get shock stroke used (mm)."""
        wt = np.linspace(0.0, wheel_travel, 200)
        inv_lr = 1.0 / self.lr_at(wt)
        return float(np.trapezoid(inv_lr, wt))

    def wheel_travel_at_stroke(self, stroke: float) -> float:
        """Invert shock_stroke_at numerically."""
        max_wt = self.wheel_travel_mm[-1]
        wts = np.linspace(0.0, max_wt, 400)
        strokes = np.array([self.shock_stroke_at(w) for w in wts])
        return float(np.interp(stroke, strokes, wts))

    @property
    def progression_pct(self) -> float:
        """Overall progression: (LR_start - LR_end) / LR_start * 100."""
        return float((self.leverage_ratio[0] - self.leverage_ratio[-1])
                     / self.leverage_ratio[0] * 100.0)

    @classmethod
    def linear(cls, max_wheel_travel: float, avg_lr: float,
               progression_pct: float = 20.0) -> LeverageCurve:
        """Convenience: linearly falling LR with given average and progression."""
        # solve (start-end)/start = p with (start+end)/2 = avg
        frac = progression_pct / 100.0
        d = frac * avg_lr / (2.0 - frac)
        start, end = avg_lr + d, avg_lr - d
        wt = np.linspace(0, max_wheel_travel, 25)
        lr = np.linspace(start, end, 25)
        return cls(wt, lr)


@dataclass
class Bike:
    """Geometry needed for the weight-distribution ("skew") model."""

    name: str
    wheelbase_mm: float
    chainstay_mm: float          # rear axle -> BB (horizontal)
    bb_height_mm: float
    head_angle_deg: float
    front_travel_mm: float
    rear_travel_mm: float
    leverage: LeverageCurve
    shock_stroke_mm: float
    bike_mass_kg: float = 16.0
    bike_cog_height_mm: float = 550.0  # approx CoG height of bike alone
    extra: dict = field(default_factory=dict)

    @property
    def front_center_mm(self) -> float:
        return self.wheelbase_mm - self.chainstay_mm
