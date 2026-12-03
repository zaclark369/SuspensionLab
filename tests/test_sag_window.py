"""The sag window brackets the recommendation: less sag needs a firmer
spring, more sag a softer one, with the point answer in between."""
import pytest

pytest.importorskip("httpx")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from suspensionlab.api import app  # noqa: E402
from suspensionlab.configio import config_to_request  # noqa: E402

client = TestClient(app)


def _post(path, w):
    return client.post("/api/recommend",
                       json={**config_to_request(path), "sag_window_pct": w}).json()


def test_coil_window_brackets_the_rate():
    body = _post("examples/forbidden_dreadnought_v2.yaml", 5)
    win, mid = body["sag_window"], body["setup"]["rear_coil_lbin"]
    assert win["firmer"]["rear_sag_pct"] == 25 and win["softer"]["rear_sag_pct"] == 35
    assert win["firmer"]["rear_coil_lbin"] > mid > win["softer"]["rear_coil_lbin"]


def test_air_window_brackets_both_pressures():
    body = _post("examples/transition_spire.yaml", 5)
    win, s = body["sag_window"], body["setup"]
    for key in ("front_pressure_psi", "rear_pressure_psi"):
        assert win["firmer"][key] > s[key] > win["softer"][key]


def test_window_off_by_default():
    assert _post("examples/transition_spire.yaml", 0)["sag_window"] is None
