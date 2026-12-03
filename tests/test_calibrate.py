"""Piston-area calibration tests."""
from dataclasses import replace

import pytest

from suspensionlab.cli import load_config
from suspensionlab.physics.calibrate import calibrate_piston_area
from suspensionlab.recommend.engine import recommend

SPIRE = "examples/transition_spire.yaml"


def _load(path=SPIRE):
    bike, rider, fork, shock, targets, _d = load_config(path)
    from suspensionlab.physics.solver import SetupTargets
    return bike, rider, fork, shock, SetupTargets(**targets)


def test_calibration_round_trips_through_recommend():
    """Calibrate to a target, apply the area, and the full pipeline should
    then output that pressure."""
    bike, rider, fork, shock, targets = _load()
    cal = calibrate_piston_area(bike, rider, fork, shock, targets,
                                known_pressure_psi=200.0, end="shock")
    tuned = replace(shock, piston_area_mm2=cal.calibrated_area_mm2)
    rec = recommend(bike, rider, fork, tuned, gradient_pct=targets.gradient_pct,
                    front_sag_pct=targets.front_sag_pct,
                    rear_sag_pct=targets.rear_sag_pct)
    assert rec.setup.rear_pressure_psi == pytest.approx(200.0, abs=2)


def test_higher_target_pressure_means_smaller_piston():
    """Pressure scales inversely with area — the physical sanity check."""
    bike, rider, fork, shock, targets = _load()
    low = calibrate_piston_area(bike, rider, fork, shock, targets, 180.0)
    high = calibrate_piston_area(bike, rider, fork, shock, targets, 260.0)
    assert high.calibrated_area_mm2 < low.calibrated_area_mm2


def test_calibrating_the_fork_end():
    bike, rider, fork, shock, targets = _load()
    cal = calibrate_piston_area(bike, rider, fork, shock, targets,
                                known_pressure_psi=80.0, end="fork")
    assert cal.end == "fork"
    tuned = replace(fork, piston_area_mm2=cal.calibrated_area_mm2)
    rec = recommend(bike, rider, tuned, shock, gradient_pct=targets.gradient_pct,
                    front_sag_pct=targets.front_sag_pct,
                    rear_sag_pct=targets.rear_sag_pct)
    assert rec.setup.front_pressure_psi == pytest.approx(80.0, abs=2)


def test_reports_current_area_and_change():
    bike, rider, fork, shock, targets = _load()
    cal = calibrate_piston_area(bike, rider, fork, shock, targets, 200.0)
    assert cal.current_area_mm2 == shock.piston_area_mm2
    assert cal.pressure_before_psi > 0
    # 200 psi is below the ~215 the preset gives, so area must grow.
    assert cal.calibrated_area_mm2 > cal.current_area_mm2
    assert cal.area_change_pct > 0


def test_calibrate_endpoint():
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app

    body = {
        "bike": {"name": "Spire", "wheelbase_mm": 1287, "chainstay_mm": 446,
                 "bb_height_mm": 350, "head_angle_deg": 63,
                 "front_travel_mm": 170, "rear_travel_mm": 170,
                 "shock_stroke_mm": 65, "bike_mass_kg": 16.5,
                 "leverage": {"avg": 2.62, "progression_pct": 23}},
        "rider": {"name": "Caz", "mass_kg": 80, "height_mm": 1780,
                  "cog_height_mm": 1000, "neutral_bias": 0.42},
        "fork_spring": {"piston_area_mm2": 900, "chamber_volume_cc": 290,
                        "stroke_mm": 170, "pressure_psi": 70,
                        "spacer_volume_cc": 7.5},
        "shock_spring": {"piston_area_mm2": 965, "chamber_volume_cc": 300,
                         "stroke_mm": 65, "pressure_psi": 190,
                         "spacer_volume_cc": 0},
        "gradient_pct": 12, "front_sag_pct": 18, "rear_sag_pct": 30,
        "shock_psi": 215,
    }
    client = TestClient(app)
    r = client.post("/api/calibrate", json=body)
    assert r.status_code == 200
    shock = r.json()["shock"]
    # 965 is already calibrated to 215 psi, so it should barely move.
    assert shock["calibrated_area_mm2"] == pytest.approx(965, abs=15)
    assert abs(shock["area_change_pct"]) < 3
    assert "fork" not in r.json()

    assert client.post("/api/calibrate",
                       json={k: v for k, v in body.items()
                             if k != "shock_psi"}).status_code == 400


def test_rejects_coil_and_unreachable_pressure():
    bike, rider, fork, shock, targets = _load("examples/spire_alloy_coil.yaml")
    with pytest.raises(ValueError, match="not an air spring"):
        calibrate_piston_area(bike, rider, fork, shock, targets, 200.0)

    bike, rider, fork, shock, targets = _load()
    with pytest.raises(ValueError, match="outside the reachable range"):
        calibrate_piston_area(bike, rider, fork, shock, targets, 5000.0)

    with pytest.raises(ValueError, match="must be 'fork' or 'shock'"):
        calibrate_piston_area(bike, rider, fork, shock, targets, 200.0,
                              end="middle")
