import pytest

from suspensionlab.models.dampers import rebound_from_reference


def test_same_load_and_temp_keeps_the_reference():
    assert rebound_from_reference(12, load_ratio=1.0, trail_temp_c=20) == (12, [])


def test_more_load_closes_less_load_opens():
    heavier, notes = rebound_from_reference(12, load_ratio=1.15)
    lighter, _ = rebound_from_reference(12, load_ratio=0.85)
    assert heavier == 10 and "closed" in notes[0]
    assert lighter == 14


def test_small_load_change_is_ignored():
    # ~3% is under half a click at 7% per click
    assert rebound_from_reference(12, load_ratio=1.03) == (12, [])


@pytest.mark.parametrize("trail_c, opened", [(20, 0), (5, 1), (-10, 2), (-40, 2), (35, 0)])
def test_cold_oil_rule(trail_c, opened):
    clicks, _ = rebound_from_reference(12, trail_temp_c=trail_c)
    assert clicks == 12 + opened


def test_clamped_to_the_adjuster():
    assert rebound_from_reference(17, trail_temp_c=-10, max_clicks=18)[0] == 18
    assert rebound_from_reference(1, load_ratio=1.5)[0] == 0


def test_api_uses_reference_only_when_saved():
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab.api import app
    from suspensionlab.configio import config_to_request

    client = TestClient(app)
    req = config_to_request("examples/transition_spire.yaml")
    plain = client.post("/api/recommend", json=req).json()
    assert "reference" not in plain["damper_clicks"]["fork_lsr"]

    req["rebound_ref"] = {"fork_clicks": 18, "shock_clicks": 12}
    body = client.post("/api/recommend", json=req).json()
    assert body["damper_clicks"]["fork_lsr"].startswith("18/")
    assert body["damper_clicks"]["shock_lsr"].startswith("12/")

    # 15 kg lighter at the reference: now heavier, so close it down.
    req["rebound_ref"]["rider_kg"] = req["rider"]["mass_kg"] - 15
    req["conditions"] = {"trail_temp_c": 5}
    body = client.post("/api/recommend", json=req).json()
    shock = int(body["damper_clicks"]["shock_lsr"].split("/")[0])
    assert shock == 11             # +16% load closes two, 5 °C opens one
    assert any("cold-oil heuristic" in r for r in body["rationale"])
