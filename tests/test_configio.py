"""YAML config -> API SetupRequest conversion (how example bikes reach the
Garage), including coil shocks which the API only recently accepts."""
import pytest

from suspensionlab.configio import config_to_request


def test_air_config_round_trips_through_the_api():
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app

    req = config_to_request("examples/transition_spire.yaml")
    # Dampers carry their own counted clicks now, not an id into a table.
    assert req["fork_damper"]["hsc"] == 5
    assert req["fork_damper"]["lsr"] == 18
    assert req["fork_damper"]["hsr"] is None    # no external HSR adjuster
    assert req["rider"]["name"] == "Caz"
    assert req["gradient_pct"] == 12

    r = TestClient(app).post("/api/recommend", json=req)
    assert r.status_code == 200
    # Same answer as the CLI gives for this config.
    assert r.json()["setup"]["rear_pressure_psi"] == pytest.approx(215, abs=3)


def test_coil_config_converts_and_the_api_accepts_it():
    """Coil shocks were previously unrepresentable in SetupRequest, so two of
    the real bikes couldn't be used in the dashboard at all."""
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app

    req = config_to_request("examples/forbidden_dreadnought_v2.yaml")
    assert "rate_n_per_mm" in req["shock_spring"]
    assert "piston_area_mm2" not in req["shock_spring"]

    body = TestClient(app).post("/api/recommend", json=req).json()
    assert body["setup"]["rear_pressure_psi"] is None
    # Same answer as the CLI path in test_validation.py.
    assert body["setup"]["rear_coil_lbin"] == pytest.approx(625, abs=25)
    assert body["shock_tokens"] is None          # coils have no tokens
    assert len(body["curves"]["shock_force"]) == 40   # curves still render


def test_leverage_is_emitted_as_exact_sample_points():
    req = config_to_request("examples/sample_bike.yaml")
    pts = req["bike"]["leverage"]["points"]
    assert len(pts) >= 2
    # sample_bike.yaml uses explicit points; first one is [0, 3.15].
    assert pts[0][0] == 0 and pts[0][1] == pytest.approx(3.15)


def test_name_override():
    req = config_to_request("examples/commencal_meta_tr.yaml", name="Meta")
    assert req["bike"]["name"] == "Meta"
