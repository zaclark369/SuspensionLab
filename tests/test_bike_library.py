"""Every shipped bike has to load and solve, the way the Garage picker loads it.

The library is typed in by hand and the API has input bounds; an entry that
fails them would show up in the dropdown and then 422 the moment someone picks
it.
"""
import pytest

pytest.importorskip("httpx")
pytest.importorskip("multipart")

from fastapi.testclient import TestClient  # noqa: E402

from suspensionlab.api import app  # noqa: E402
from suspensionlab.configio import config_to_request  # noqa: E402
from suspensionlab.models.bike_library import load_library  # noqa: E402

client = TestClient(app)
BASE = config_to_request("examples/transition_spire.yaml")
FRAME = ("wheelbase_mm", "chainstay_mm", "bb_height_mm", "head_angle_deg",
         "front_travel_mm", "rear_travel_mm", "shock_stroke_mm")


def test_endpoint_serves_the_library_with_derived_leverage():
    body = client.get("/api/bike-library").json()
    assert len(body) == len(load_library()) > 0
    assert all(b["avg_lr"] == round(b["rear_travel_mm"] / b["shock_stroke_mm"], 3)
               for b in body)


@pytest.mark.parametrize("e", load_library(), ids=lambda e: e["slug"])
def test_entry_loads_and_solves(e):
    # Mirrors BikeLibraryPicker in dashboard/src/components/garage.tsx: frame
    # from the library, no tokens and no damper clicks carried over.
    req = {
        **BASE,
        "bike": {"name": e["name"], **{k: e[k] for k in FRAME},
                 "bike_mass_kg": e.get("bike_mass_kg") or 16.0,
                 "leverage": {"avg": e["avg_lr"],
                              "progression_pct": e["progression_pct"]}},
        "fork_spring": {**BASE["fork_spring"], "stroke_mm": e["front_travel_mm"],
                        "spacer_volume_cc": 0, "token_cc": None, "max_tokens": None},
        "shock_spring": {**BASE["shock_spring"], "stroke_mm": e["shock_stroke_mm"],
                         "spacer_volume_cc": 0, "token_cc": None, "max_tokens": None},
        "fork_damper": None,
        "shock_damper": None,
    }
    r = client.post("/api/recommend", json=req)
    assert r.status_code == 200, r.text
    assert r.json()["setup"]["front_pressure_psi"] > 0
