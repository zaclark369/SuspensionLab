"""Damper offsets derived from logged run feedback."""
import pytest

from suspensionlab.models.bike import Bike, LeverageCurve
from suspensionlab.models.rider import Rider
from suspensionlab.models.springs import AirSpring
from suspensionlab.recommend.engine import recommend
from suspensionlab.recommend.feedback import MAX_OFFSET, offsets_from_runs


def _runs(*tag_lists):
    return [{"tags": list(t)} for t in tag_lists]


def _setup():
    bike = Bike(name="t", wheelbase_mm=1250, chainstay_mm=440, bb_height_mm=345,
                head_angle_deg=64, front_travel_mm=160, rear_travel_mm=160,
                shock_stroke_mm=65, bike_mass_kg=16,
                leverage=LeverageCurve.linear(160, 2.5, 25))
    fork = AirSpring(piston_area_mm2=900, chamber_volume_cc=290,
                     stroke_mm=160, pressure_psi=70)
    shock = AirSpring(piston_area_mm2=965, chamber_volume_cc=300,
                      stroke_mm=65, pressure_psi=200)
    return bike, Rider(name="Caz", mass_kg=80), fork, shock


def test_no_runs_means_no_offset():
    off = offsets_from_runs([])
    assert off.is_zero and off.runs_used == 0


def test_untagged_runs_are_ignored():
    off = offsets_from_runs(_runs([], ["nonsense"]))
    assert off.is_zero and off.runs_used == 0


def test_harsh_opens_compression_wallowy_closes_it():
    harsh = offsets_from_runs(_runs(["harsh"], ["harsh"]))
    wallow = offsets_from_runs(_runs(["wallowy"], ["wallowy"]))
    assert harsh.compression > 0        # more open
    assert wallow.compression < 0       # firmer
    assert wallow.rebound < 0           # and slower


def test_balanced_counts_but_moves_nothing():
    off = offsets_from_runs(_runs(["balanced"], ["balanced"]))
    assert off.runs_used == 2
    assert off.is_zero


def test_conflicting_feedback_cancels():
    off = offsets_from_runs(_runs(["harsh"], ["wallowy"]))
    assert off.compression == 0.0


def test_offset_is_clamped():
    """Twenty harsh runs must not drive an adjuster wide open — at that point
    the spring is wrong, not the damper."""
    off = offsets_from_runs(_runs(*[["harsh"]] * 20))
    assert off.compression <= MAX_OFFSET


def test_feedback_shifts_the_recommendation_and_is_explained():
    bike, rider, fork, shock = _setup()
    base = recommend(bike, rider, fork, shock)
    off = offsets_from_runs(_runs(["harsh"], ["harsh"], ["harsh"]))
    tuned = recommend(bike, rider, fork, shock, feedback=off)

    assert tuned.dampers.fork_lsc > base.dampers.fork_lsc
    assert tuned.dampers.shock_lsc > base.dampers.shock_lsc
    # Rebound untouched: "harsh" says nothing about it.
    assert tuned.dampers.fork_lsr == base.dampers.fork_lsr
    assert any("3 logged runs" in r and "3x harsh" in r for r in tuned.rationale)


def test_adjusters_stay_inside_the_fraction_range():
    bike, rider, fork, shock = _setup()
    for tag in ("harsh", "wallowy"):
        rec = recommend(bike, rider, fork, shock,
                        feedback=offsets_from_runs(_runs(*[[tag]] * 20)))
        for v in vars(rec.dampers).values():
            assert 0.0 <= v <= 1.0


def test_endpoint_uses_only_this_riders_runs(tmp_path, monkeypatch):
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    from suspensionlab import runs

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr("suspensionlab.jobs.DB_PATH", db)
    runs.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)

    body = {
        "bike": {"name": "t", "wheelbase_mm": 1250, "chainstay_mm": 440,
                 "bb_height_mm": 345, "head_angle_deg": 64,
                 "front_travel_mm": 160, "rear_travel_mm": 160,
                 "shock_stroke_mm": 65, "bike_mass_kg": 16,
                 "leverage": {"avg": 2.5, "progression_pct": 25}},
        "rider": {"name": "Caz", "mass_kg": 80},
        "fork_spring": {"piston_area_mm2": 900, "chamber_volume_cc": 290,
                        "stroke_mm": 160, "pressure_psi": 70},
        "shock_spring": {"piston_area_mm2": 965, "chamber_volume_cc": 300,
                         "stroke_mm": 65, "pressure_psi": 200},
    }
    plain = client.post("/api/recommend", json=body).json()

    for name, tag in (("Caz", "harsh"), ("Someone Else", "wallowy")):
        client.post("/api/runs", json={"bike_name": "t", "rider_name": name,
                                       "settings": body, "result": {},
                                       "note": "", "tags": [tag]})

    tuned = client.post("/api/recommend",
                        json={**body, "use_feedback": True}).json()
    # Caz logged "harsh", so compression opens. The other rider's "wallowy"
    # would have pushed the other way if names weren't filtered.
    assert tuned["dampers"]["fork_lsc"] > plain["dampers"]["fork_lsc"]
    assert any("1 logged run" in r for r in tuned["rationale"])
