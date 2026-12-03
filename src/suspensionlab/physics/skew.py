"""Front/rear wheel load ("skew") model on an inclined plane.

Textbook statics: resolve the combined bike + rider centre of gravity on an
inclined plane and take moments about each contact patch to get the static
front/rear wheel loads. Rider bias (from the vision pipeline, the two-scale
measurement, or manual input) shifts the CoG fore/aft.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

G = 9.80665


@dataclass
class SkewResult:
    front_load_n: float
    rear_load_n: float

    @property
    def total_n(self) -> float:
        return self.front_load_n + self.rear_load_n

    @property
    def front_fraction(self) -> float:
        return self.front_load_n / self.total_n

    @property
    def rear_fraction(self) -> float:
        return self.rear_load_n / self.total_n

    @property
    def skew(self) -> float:
        """Rear-minus-front load fraction. Positive = rear-biased."""
        return self.rear_fraction - self.front_fraction


@dataclass
class ScaleReading:
    """Rider bias measured directly, from a scale under each wheel."""
    bias: float
    rider_mass_kg: float
    front_fraction: float
    total_kg: float
    # Non-fatal sanity notes. A wrong unit, swapped scales or a bad
    # bike_mass_kg all produce arithmetic that "works" but is nonsense, and
    # this feeds a rider profile that drives every recommendation.
    warnings: list = field(default_factory=list)


def _sanity_warnings(bias: float, rider_mass_kg: float) -> list[str]:
    out = []
    if not 30.0 <= rider_mass_kg <= 150.0:
        out.append(
            f"Implied rider mass is {rider_mass_kg:.1f} kg — check you entered "
            "the scale readings in the unit shown, and that the bike's mass is "
            "right.")
    if not 0.25 <= bias <= 0.60:
        out.append(
            f"Bias of {bias:.3f} is outside the usual 0.25-0.60 range — check "
            "the scales aren't swapped (front vs rear) and that the wheelbase "
            "and bike mass are correct.")
    return out


def bias_from_scales(bike, front_kg: float, rear_kg: float) -> ScaleReading:
    """Invert the level-ground load split to get the rider's fore-aft bias.

    Put a scale under each wheel, stand on the bike in your normal riding
    position on LEVEL ground, and read both. This measures the same quantity
    `wheel_loads()` computes, so it can be run backwards — giving a directly
    measured `neutral_bias` instead of the 0.42 assumption, and a ground truth
    to calibrate the camera-based bias against.

    Derivation (theta = 0, so cos = 1, sin = 0):
        N_front = W * x / L,  W = (m_r + m_b) * g,  x = combined CoG from rear
        x = (m_r * bias * L + m_b * x_b) / (m_r + m_b)
    Weight cancels to mass, giving
        bias = (front_kg * L - m_b * x_b) / (m_r * L)
    """
    total = front_kg + rear_kg
    m_b = bike.bike_mass_kg
    m_r = total - m_b
    if m_r <= 0:
        raise ValueError(
            f"scales total {total:.1f} kg is not more than the bike's "
            f"{m_b:.1f} kg — check the readings and bike_mass_kg")

    L = bike.wheelbase_mm
    x_b = bike.chainstay_mm / bike.wheelbase_mm * L * 0.98  # matches wheel_loads
    bias = (front_kg * L - m_b * x_b) / (m_r * L)
    return ScaleReading(bias=float(bias), rider_mass_kg=float(m_r),
                        front_fraction=float(front_kg / total),
                        total_kg=float(total),
                        warnings=_sanity_warnings(float(bias), float(m_r)))


def wheel_loads(bike, rider, gradient_pct: float = 0.0,
                rider_bias: float | None = None) -> SkewResult:
    """Static wheel loads for the combined bike+rider system.

    gradient_pct : downhill positive (30 ~ a steep descent; 10-15 trail)
    rider_bias   : rider CoG position as fraction of wheelbase from the
                   rear axle (overrides rider.neutral_bias). The vision
                   pipeline outputs deltas applied to neutral_bias.
    """
    theta = np.arctan(gradient_pct / 100.0)
    L = bike.wheelbase_mm

    bias = rider.neutral_bias if rider_bias is None else rider_bias

    # Combined CoG (horizontal distance from rear axle, and height)
    m_r, m_b = rider.mass_kg, bike.bike_mass_kg
    x_r = bias * L
    x_b = bike.chainstay_mm / bike.wheelbase_mm * L * 0.98  # bike CoG ~ near BB
    x = (m_r * x_r + m_b * x_b) / (m_r + m_b)
    h = (m_r * rider.cog_height_mm + m_b * bike.bike_cog_height_mm) / (m_r + m_b)

    W = (m_r + m_b) * G

    # Moments about rear contact patch, slope-aligned axes.
    # Normal loads on an incline: weight component perpendicular = W cos(theta),
    # component along slope = W sin(theta) acting at height h (shifts load to
    # the downhill/front wheel on a descent).
    N_front = W * (x * np.cos(theta) + h * np.sin(theta)) / L
    N_rear = W * np.cos(theta) - N_front
    return SkewResult(front_load_n=float(N_front), rear_load_n=float(N_rear))
