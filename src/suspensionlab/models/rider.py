"""Rider model."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Rider:
    name: str
    mass_kg: float                 # riding weight incl. gear
    height_mm: float = 1780.0
    cog_height_mm: float = 1000.0  # CoG height above ground in attack position
    # Fore-aft CoG position as fraction of wheelbase from the REAR axle,
    # in neutral attack position on level ground. 0.5 = centred.
    neutral_bias: float = 0.42     # most riders sit slightly rearward
    # The furthest forward and back this rider gets, weighed on two scales.
    # They calibrate the camera; without them it assumes 0.55 / 0.25.
    forward_bias: float | None = None
    back_bias: float | None = None
