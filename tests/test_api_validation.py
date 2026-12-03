"""The API rejects physically impossible input instead of answering it.

Before these bounds, a rider saved at -90 kg came back with a full
recommendation, and a bias of 7.5 was stored without complaint. The dashboard
checks too, but the API is the one place every client passes through.
"""
import pytest

pytest.importorskip("httpx")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from suspensionlab.api import app  # noqa: E402
from suspensionlab.configio import config_to_request  # noqa: E402

client = TestClient(app)
GOOD = config_to_request("examples/transition_spire.yaml")


def _with(**rider):
    return {**GOOD, "rider": {**GOOD["rider"], **rider}}


def test_real_config_still_accepted():
    assert client.post("/api/recommend", json=GOOD).status_code == 200


@pytest.mark.parametrize("rider", [
    {"mass_kg": -90},         # the bug the dashboard QA found
    {"mass_kg": 0},           # a backspaced field
    {"neutral_bias": 7.5},    # a percentage typed as a fraction
    {"neutral_bias": 0},
])
def test_impossible_rider_rejected(rider):
    assert client.post("/api/recommend", json=_with(**rider)).status_code == 422


def test_zero_piston_area_rejected():
    # Used to come back as a 700 psi "recommendation".
    body = {**GOOD, "fork_spring": {**GOOD["fork_spring"], "piston_area_mm2": 0}}
    assert client.post("/api/recommend", json=body).status_code == 422


def test_rider_profile_bounds(tmp_path, monkeypatch):
    from suspensionlab import riders
    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr("suspensionlab.jobs.DB_PATH", db)
    riders.init_db(db)

    assert client.post("/api/riders", json={"name": "", "mass_kg": 80}).status_code == 422
    assert client.post("/api/riders", json={"name": "x", "mass_kg": -90}).status_code == 422
    rid = client.post("/api/riders", json={"name": "x", "mass_kg": 80}).json()["id"]
    assert client.patch(f"/api/riders/{rid}", json={"neutral_bias": 7.5}).status_code == 422
    assert client.patch(f"/api/riders/{rid}", json={"neutral_bias": 0.45}).status_code == 200
