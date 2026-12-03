"""Regression tests against Caz's REAL, measured setups.

These lock in the model-vs-reality agreement documented in
docs/validation.md. If a physics change breaks one of these, the model
has drifted away from a known-good real-world setting — investigate before
adjusting the expected values.

Ground truth (owner-measured):
  - Transition Spire LG (air): 215 psi shock / 76 psi fork, Caz at 92.4 kg.
    Piston areas are calibrated TO these, so they are calibration checks.
  - Transition Spire MD alloy: Sprindex 450-500 lb/in coil.
  - Forbidden Dreadnought V2: Push Eleven Six 550 lb/in coil.

Both coil tests run at the owner's real weight plus an assumed 4 kg of kit,
at 30% sag, the middle of the 25-35% both owners aim for. The Spire lands in
its owner's range; the Dreadnought reads 625 against 550, and only reaches
550 at about 33% sag. See docs/validation.md. These guard against physics
regressions; they don't prove the prediction.
"""
import pytest

from suspensionlab.cli import load_config
from suspensionlab.recommend.engine import recommend


def _solve(config: str):
    bike, rider, fork, shock, targets, _dampers = load_config(config)
    return recommend(bike, rider, fork, shock, **targets)


def test_spire_air_shock_matches_known_good_pressure():
    rec = _solve("examples/transition_spire.yaml")
    # Calibration check: piston_area was fitted to hit this.
    assert rec.setup.rear_pressure_psi == pytest.approx(215, abs=3)


def test_dreadnought_coil_at_owners_weight():
    """Owner runs 550; at 30% sag the model says 625. Pins the gap so a
    change that moves it shows up, in either direction."""
    rec = _solve("examples/forbidden_dreadnought_v2.yaml")
    assert rec.setup.rear_coil_lbin == pytest.approx(625, abs=25)


def test_spire_alloy_coil_lands_in_sprindex_range():
    rec = _solve("examples/spire_alloy_coil.yaml")
    assert 450 <= rec.setup.rear_coil_lbin <= 500


def test_springs_are_solved_on_level_ground_not_the_gradient():
    """The core fix: sag is a level-ground measurement, so changing the
    gradient must NOT move the spring recommendation (it only changes the
    reported descending load balance). Guards against regressing to the
    tilted-load solve, which read coil rates 30-40% low."""
    bike, rider, fork, shock, targets, _d = load_config(
        "examples/forbidden_dreadnought_v2.yaml")
    flat = recommend(bike, rider, fork, shock, **{**targets, "gradient_pct": 0})
    steep = recommend(bike, rider, fork, shock, **{**targets, "gradient_pct": 30})
    assert flat.setup.rear_coil_lbin == steep.setup.rear_coil_lbin
    assert flat.setup.front_pressure_psi == steep.setup.front_pressure_psi
    # ...but the reported load split DOES respond to the gradient.
    assert steep.setup.front_load_n > flat.setup.front_load_n
