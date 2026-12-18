"""Garage-to-trail pressure: the gas law, and the API field that carries it."""
import pytest

from suspensionlab.physics.conditions import ambient_pa, garage_psi


def test_same_conditions_change_nothing():
    assert garage_psi(76, garage_temp_c=18, trail_temp_c=18,
                      garage_elev_m=400, trail_elev_m=400) == pytest.approx(76)


def test_cold_trail_needs_more_in_the_garage():
    # 20 C garage, 0 C trail: a sealed 76 psi fork loses ~6 psi, so pump ~6 more.
    g = garage_psi(76, garage_temp_c=20, trail_temp_c=0)
    assert 81 < g < 83


def test_altitude_reads_higher_so_pump_less():
    # Thinner air outside at 1,500 m: the same charge reads ~2.5 psi higher.
    g = garage_psi(76, garage_temp_c=20, trail_temp_c=20, trail_elev_m=1500)
    assert 73 < g < 74
    assert ambient_pa(1500) == pytest.approx(84_556, rel=1e-3)


def test_round_trip_matches_the_forecast_direction():
    # Pump the garage value, carry the sealed chamber to the trail: the gauge
    # there should read the target again.
    from suspensionlab.models.springs import PSI_TO_PA
    g = garage_psi(215, garage_temp_c=22, trail_temp_c=17,
                   garage_elev_m=200, trail_elev_m=1800)
    abs_at_trail = (g * PSI_TO_PA + ambient_pa(200)) * (17 + 273.15) / (22 + 273.15)
    assert (abs_at_trail - ambient_pa(1800)) / PSI_TO_PA == pytest.approx(215)


def test_api_returns_garage_values():
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app
    from suspensionlab.configio import config_to_request

    client = TestClient(app)
    req = config_to_request("examples/transition_spire.yaml")
    plain = client.post("/api/recommend", json=req).json()
    assert plain["garage"] is None

    req["conditions"] = {"garage_temp_c": 20, "trail_temp_c": 0}
    body = client.post("/api/recommend", json=req).json()
    trail = body["setup"]["front_pressure_psi"]
    assert body["garage"]["front_pressure_psi"] > trail
    assert any("don't adjust it hot" in r for r in body["rationale"])

    req["conditions"]["trail_temp_c"] = 90
    assert client.post("/api/recommend", json=req).status_code == 422
