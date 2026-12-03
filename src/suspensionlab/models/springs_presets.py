"""Volume-spacer (token) sizes for common forks and shocks.

This is the ONLY component data shipped, because it's the only kind we can
stand behind: token volumes are published by the manufacturer and measurable
with a syringe. Piston areas and chamber volumes used to live here too — they
were reverse-fitted estimates, and shipping a guess under a product name lends
it authority it hasn't earned. Enter those per bike, or fit piston area to a
pressure you know works with `suspensionlab calibrate`.

Used only to convert a spacer volume into a fittable token count; nothing
here feeds the spring force model.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TokenSpec:
    name: str
    token_cc: float       # volume of one spacer/token
    max_tokens: int       # most the part accepts


FORK_TOKENS = {
    "rockshox-zeb": TokenSpec("RockShox Zeb (DebonAir+)", 7.5, 4),
    "rockshox-lyrik": TokenSpec("RockShox Lyrik (DebonAir+)", 5.5, 5),
    "rockshox-pike": TokenSpec("RockShox Pike (DebonAir+)", 5.5, 4),
    "fox-40": TokenSpec("Fox 40 Float", 9.0, 5),
    "fox-38": TokenSpec("Fox 38 Float", 9.0, 5),
    "fox-36": TokenSpec("Fox 36 Float", 9.0, 5),
}

SHOCK_TOKENS = {
    "rockshox-superdeluxe": TokenSpec("RockShox Super Deluxe (air)", 3.0, 6),
    "rockshox-vivid-air": TokenSpec("RockShox Vivid (air)", 5.0, 5),
    "fox-float-x": TokenSpec("Fox Float X", 4.0, 6),
    "fox-float-x2": TokenSpec("Fox Float X2", 0.75, 8),
}
