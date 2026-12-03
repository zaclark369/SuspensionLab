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
