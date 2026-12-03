"""Two-scale bias measurement — the inverse of the level-ground load split."""
import pytest

from suspensionlab.cli import load_config
from suspensionlab.physics.skew import G, bias_from_scales, wheel_loads


def _spire():
    bike, rider, *_ = load_config("examples/transition_spire.yaml")
    return bike, rider


@pytest.mark.parametrize("true_bias", [0.35, 0.42, 0.50, 0.55])
def test_scales_round_trip_the_forward_model(true_bias):
    """Forward: bias -> wheel loads. Backward: scale readings -> bias.
    They must agree, or the measurement can't replace the assumption."""
    bike, rider = _spire()
    loads = wheel_loads(bike, rider, gradient_pct=0.0, rider_bias=true_bias)

    # What the scales would read (N -> kg).
    front_kg = loads.front_load_n / G
    rear_kg = loads.rear_load_n / G

    measured = bias_from_scales(bike, front_kg, rear_kg)
    assert measured.bias == pytest.approx(true_bias, abs=1e-6)
    assert measured.rider_mass_kg == pytest.approx(rider.mass_kg, abs=1e-6)


def test_reports_front_fraction_and_total():
    bike, _rider = _spire()
    m = bias_from_scales(bike, front_kg=40.0, rear_kg=60.0)
    assert m.total_kg == 100.0
    assert m.front_fraction == pytest.approx(0.40)
    # Rider mass = total minus the bike's own 16.5 kg.
    assert m.rider_mass_kg == pytest.approx(83.5)


def test_more_weight_on_the_front_scale_means_more_forward_bias():
    bike, _rider = _spire()
    back = bias_from_scales(bike, front_kg=35.0, rear_kg=65.0).bias
    fwd = bias_from_scales(bike, front_kg=50.0, rear_kg=50.0).bias
    assert fwd > back


def test_rejects_readings_lighter_than_the_bike():
    bike, _rider = _spire()
    with pytest.raises(ValueError, match="not more than the bike"):
        bias_from_scales(bike, front_kg=5.0, rear_kg=5.0)


def test_plausible_reading_has_no_warnings():
    bike, _rider = _spire()
    m = bias_from_scales(bike, front_kg=45.0, rear_kg=51.5)
    assert m.warnings == []


def test_wrong_unit_is_flagged_not_silently_accepted():
    """Entering lb into kg fields "works" arithmetically but implies a ~27 kg
    rider — it must not land in a profile unremarked."""
    bike, _rider = _spire()
    m = bias_from_scales(bike, front_kg=51.0 / 2.2046, rear_kg=45.5 / 2.2046)
    assert m.rider_mass_kg < 30
    assert any("rider mass" in w for w in m.warnings)


def test_swapped_scales_flagged_by_implausible_bias():
    bike, _rider = _spire()
    # Nearly all the weight on the front wheel -> bias far outside normal.
    m = bias_from_scales(bike, front_kg=80.0, rear_kg=16.5)
    assert not 0.25 <= m.bias <= 0.60
    assert any("swapped" in w for w in m.warnings)


def test_warnings_reach_the_api():
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app

    bike = {"name": "Spire", "wheelbase_mm": 1287, "chainstay_mm": 446,
            "bb_height_mm": 350, "head_angle_deg": 63, "front_travel_mm": 170,
            "rear_travel_mm": 170, "shock_stroke_mm": 65, "bike_mass_kg": 16.5,
            "leverage": {"avg": 2.62, "progression_pct": 23}}
    body = TestClient(app).post("/api/scales", json={
        "bike": bike, "front_kg": 23.1, "rear_kg": 20.6}).json()
    assert body["warnings"]
