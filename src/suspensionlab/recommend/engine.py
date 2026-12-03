"""Recommendation engine: measured rider bias + physics solver -> settings.

Two different kinds of output, deliberately kept separate. Spring rates come
from the solver and are deterministic physics. Damper clicks are heuristic —
informed by frame progression, spring choice and how much the rider moves —
and are presented as starting brackets, never as derived truth.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ..models.springs import AirSpring, CoilSpring
from ..physics.solver import SetupTargets, SolvedSetup, solve
from ..vision.bias import BiasSeries
from .feedback import DamperOffsets


@dataclass
class DamperSuggestion:
    """Clicks FROM CLOSED, as fractions of the adjuster range so it maps
    onto any damper (convert with the damper's total click count)."""
    fork_hsc: float
    fork_lsc: float
    fork_hsr: float
    fork_lsr: float
    shock_hsc: float
    shock_lsc: float
    shock_hsr: float
    shock_lsr: float

    def to_clicks(self, ranges: dict) -> dict:
        return {k: round(getattr(self, k) * ranges.get(k, 16))
                for k in vars(self)}


def _spacer_target(spring: AirSpring, chamber_fraction: float,
                   up: bool) -> tuple[float, int | None]:
    """Spacer volume for a target fraction of chamber volume, snapped to whole
    tokens when the part's token size is known.

    Returns (cc, token_count). token_count is None for a spring with no token
    data — then the raw cc target is used, as before.
    """
    target_cc = chamber_fraction * spring.chamber_volume_cc
    if not spring.token_cc:
        return round(target_cc, 2), None
    n = math.ceil(target_cc / spring.token_cc) if up \
        else round(target_cc / spring.token_cc)
    if spring.max_tokens is not None:
        n = min(n, spring.max_tokens)
    return round(n * spring.token_cc, 2), int(n)


def _describe(cc: float, tokens: int | None) -> str:
    if tokens is None:
        return f"{cc:g}cc spacers"
    if tokens == 0:
        return "no volume spacers"
    return f"{tokens} token{'s' if tokens != 1 else ''} ({cc:g}cc)"


def _apply_feedback(d: DamperSuggestion, off) -> DamperSuggestion:
    """Shift every adjuster by the rider's logged-feedback offset, clamped to
    the 0..1 fraction-open range."""
    def shift(v: float, delta: float) -> float:
        return round(min(1.0, max(0.0, v + delta)), 3)

    c, r = off.compression, off.rebound
    return DamperSuggestion(
        fork_hsc=shift(d.fork_hsc, c), fork_lsc=shift(d.fork_lsc, c),
        fork_hsr=shift(d.fork_hsr, r), fork_lsr=shift(d.fork_lsr, r),
        shock_hsc=shift(d.shock_hsc, c), shock_lsc=shift(d.shock_lsc, c),
        shock_hsr=shift(d.shock_hsr, r), shock_lsr=shift(d.shock_lsr, r),
    )


@dataclass
class Recommendation:
    setup: SolvedSetup
    dampers: DamperSuggestion
    volume_spacers_cc: float
    rationale: list = field(default_factory=list)
    # Whole tokens the spacer volume corresponds to; None when the shock's
    # token size isn't known (explicit config without token_cc).
    volume_spacer_tokens: int | None = None


def recommend(bike, rider, fork_spring: AirSpring,
              shock_spring: AirSpring | CoilSpring,
              bias: BiasSeries | None = None,
              gradient_pct: float = 30.0,
              front_sag_pct: float = 20.0,
              rear_sag_pct: float = 30.0,
              feedback: DamperOffsets | None = None) -> Recommendation:
    rationale = []

    targets = SetupTargets(gradient_pct=gradient_pct,
                           front_sag_pct=front_sag_pct,
                           rear_sag_pct=rear_sag_pct)
    if bias is not None:
        targets.rider_bias = bias.mean
        rationale.append(
            f"Measured mean bias {bias.mean:.3f} (σ={bias.std:.3f}) used "
            f"instead of assumed neutral {rider.neutral_bias:.3f}.")

    # --- Volume spacer logic. Tuning philosophy: on an already-progressive
    # frame, prefer a linear air spring with few or no spacers and control
    # bottom-out with high-speed compression instead of stacking tokens.
    #
    # The target is a FRACTION of chamber volume (that's what actually sets
    # the ramp-up), so it scales with can size instead of assuming a ~300cc
    # shock. When the part's token size is known the result is rounded to
    # whole tokens, because that's all you can physically fit.
    prog = bike.leverage.progression_pct
    tokens = None
    if isinstance(shock_spring, AirSpring):
        if prog >= 20:
            spacers, tokens = 0.0, 0
            rationale.append(
                f"Frame progression {prog:.0f}% ≥ 20%: run zero volume "
                "spacers; control bottom-out with HSC instead.")
        elif prog >= 12:
            spacers, tokens = _spacer_target(shock_spring, 0.007, up=False)
            rationale.append(
                f"Moderate frame progression ({prog:.0f}%): "
                f"{_describe(spacers, tokens)}.")
        else:
            # Linear frame: round UP — err toward bottom-out protection.
            spacers, tokens = _spacer_target(shock_spring, 0.014, up=True)
            rationale.append(
                f"Linear frame ({prog:.0f}% progression): "
                f"{_describe(spacers, tokens)} to protect against bottom-out.")
        shock_spring = shock_spring.with_spacers(spacers)
    else:
        spacers = 0.0

    setup = solve(bike, rider, fork_spring, shock_spring, targets)
    rationale += setup.notes

    # --- Damper heuristics (fractions open-from-closed; 0=closed, 1=open)
    linear_setup = (isinstance(shock_spring, AirSpring)
                    and spacers == 0 and prog >= 20)
    hsc_shock = 0.45 if linear_setup else 0.6
    if linear_setup:
        rationale.append("Linear air spring: HSC closed further to manage "
                         "deep-stroke speed.")

    dyn = bias.std if bias is not None else 0.04
    # An active rider (high bias variance) benefits from slightly faster
    # rebound and lighter LSC to keep the bike dynamic.
    lsc = 0.5 + min(dyn * 2.0, 0.15)
    reb = 0.5 + min(dyn * 2.5, 0.2)
    if bias is not None and dyn > 0.05:
        rationale.append("High rider movement: slightly faster rebound and "
                         "lighter LSC for a more dynamic bike.")

    dampers = DamperSuggestion(
        fork_hsc=0.55, fork_lsc=lsc, fork_hsr=reb, fork_lsr=reb,
        shock_hsc=hsc_shock, shock_lsc=lsc - 0.05,
        shock_hsr=reb, shock_lsr=reb,
    )

    if feedback is not None and not feedback.is_zero:
        dampers = _apply_feedback(dampers, feedback)
        rationale.append(feedback.describe())

    return Recommendation(setup=setup, dampers=dampers,
                          volume_spacers_cc=spacers, rationale=rationale,
                          volume_spacer_tokens=tokens)
