"""Rider profiles + Phase 3 cross-bike bias transfer."""
import pytest

from suspensionlab import garage, riders

CAZ = {"name": "Caz", "mass_kg": 80, "height_mm": 1780,
       "cog_height_mm": 1000, "neutral_bias": 0.42}

BIKE_CONFIG = {
    "bike": {"name": "Druid", "wheelbase_mm": 1259, "chainstay_mm": 452,
             "bb_height_mm": 337, "head_angle_deg": 65.0,
             "front_travel_mm": 150, "rear_travel_mm": 130,
             "shock_stroke_mm": 50, "bike_mass_kg": 15.5,
             "leverage": {"avg": 2.6, "progression_pct": 30}},
    "rider": {"name": "someone else", "mass_kg": 60, "height_mm": 1600,
              "cog_height_mm": 900, "neutral_bias": 0.5},
    "fork_spring": {"piston_area_mm2": 1000, "chamber_volume_cc": 250,
                    "stroke_mm": 150, "pressure_psi": 70,
                    "spacer_volume_cc": 0},
    "shock_spring": {"piston_area_mm2": 965, "chamber_volume_cc": 300,
                     "stroke_mm": 50, "pressure_psi": 190,
                     "spacer_volume_cc": 0},
    "gradient_pct": 12, "front_sag_pct": 18, "rear_sag_pct": 32,
}


def test_rider_crud_and_bias_profile(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    riders.init_db(db)

    rid = riders.save_rider(CAZ, db)
    assert riders.get_rider(rid, db)["name"] == "Caz"
    assert riders.get_rider(rid, db)["bias_mean"] is None

    riders.set_bias_profile(rid, 0.455, 0.031, db_path=db)
    r = riders.get_rider(rid, db)
    assert r["bias_mean"] == 0.455 and r["bias_std"] == 0.031
    assert r["bias_source"] == "measured"

    assert len(riders.list_riders(db)) == 1
    riders.delete_rider(rid, db)
    assert riders.get_rider(rid, db) is None


def test_apply_to_config_overwrites_rider_and_carries_bias():
    rider = {**CAZ, "bias_mean": 0.455, "bias_std": 0.031}
    out = riders.apply_to_config(rider, BIKE_CONFIG)

    # Rider replaced...
    assert out["rider"]["name"] == "Caz"
    assert out["rider"]["mass_kg"] == 80
    # ...measured bias carried...
    assert out["measured_bias_mean"] == 0.455
    assert out["measured_bias_std"] == 0.031
    # ...and the bike itself untouched.
    assert out["bike"] == BIKE_CONFIG["bike"]
    assert out["shock_spring"] == BIKE_CONFIG["shock_spring"]
    assert BIKE_CONFIG["rider"]["name"] == "someone else"  # no mutation


def test_apply_without_measured_bias_omits_it():
    out = riders.apply_to_config({**CAZ}, BIKE_CONFIG)
    assert "measured_bias_mean" not in out
    assert out["rider"]["neutral_bias"] == 0.42


def test_transfer_endpoint_changes_the_recommendation(tmp_path, monkeypatch):
    """The Phase 3 payoff: a bike this rider has never set up gets a
    recommendation driven by their measured bias."""
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr("suspensionlab.jobs.DB_PATH", db)
    riders.init_db(db)
    garage.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)

    bike_id = client.post("/api/bikes",
                          json={"name": "Druid", "config": BIKE_CONFIG}).json()["id"]
    rider_id = client.post("/api/riders", json=CAZ).json()["id"]

    # Strongly forward-biased measurement so the effect is unambiguous.
    client.put(f"/api/riders/{rider_id}/bias",
               json={"bias_mean": 0.52, "bias_std": 0.03})

    r = client.post(f"/api/riders/{rider_id}/apply/{bike_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["transferred_bias"] == 0.52
    assert body["config"]["rider"]["name"] == "Caz"

    rec = body["recommendation"]
    assert any("Measured mean bias" in n for n in rec["rationale"])
    # Forward bias loads the front wheel more than the config's own rider.
    baseline = client.post("/api/recommend", json=BIKE_CONFIG).json()
    assert rec["setup"]["front_load_n"] > baseline["setup"]["front_load_n"]

    assert client.post(f"/api/riders/{rider_id}/apply/nope").status_code == 404
    assert client.post("/api/riders/nope/apply/x").status_code == 404


def test_update_rider_changes_the_static_baseline(tmp_path):
    """A rider's neutral_bias must be updatable — it was frozen at creation,
    so a scales measurement could never reach the saved profile."""
    db = str(tmp_path / "jobs.sqlite")
    riders.init_db(db)
    rid = riders.save_rider(CAZ, db)
    assert riders.get_rider(rid, db)["neutral_bias"] == 0.42

    riders.update_rider(rid, {"neutral_bias": 0.567, "mass_kg": 82.0}, db)
    r = riders.get_rider(rid, db)
    assert r["neutral_bias"] == 0.567
    assert r["mass_kg"] == 82.0
    assert r["name"] == "Caz"                    # untouched

    # None and unknown fields are ignored, not written as NULL.
    riders.update_rider(rid, {"mass_kg": None, "bogus": 1}, db)
    assert riders.get_rider(rid, db)["mass_kg"] == 82.0


def test_patch_endpoint_and_transfer_uses_the_new_baseline(tmp_path, monkeypatch):
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr("suspensionlab.jobs.DB_PATH", db)
    riders.init_db(db)
    garage.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)

    bike_id = client.post("/api/bikes",
                          json={"name": "Druid", "config": BIKE_CONFIG}).json()["id"]
    rider_id = client.post("/api/riders", json=CAZ).json()["id"]

    before = client.post(f"/api/riders/{rider_id}/apply/{bike_id}").json()
    # Move the baseline forward: more weight on the front wheel.
    patched = client.patch(f"/api/riders/{rider_id}",
                           json={"neutral_bias": 0.56}).json()
    assert patched["neutral_bias"] == 0.56

    after = client.post(f"/api/riders/{rider_id}/apply/{bike_id}").json()
    assert (after["recommendation"]["setup"]["front_load_n"]
            > before["recommendation"]["setup"]["front_load_n"])

    assert client.patch("/api/riders/nope", json={"mass_kg": 80}).status_code == 404


def test_old_riders_table_gains_extreme_columns(tmp_path):
    """A riders table from before forward/back bias existed is upgraded in
    place, and its existing rows survive."""
    import sqlite3
    db = str(tmp_path / "jobs.sqlite")
    with sqlite3.connect(db) as c:
        c.execute("""CREATE TABLE riders (id TEXT PRIMARY KEY,
            created_at REAL NOT NULL, name TEXT NOT NULL, mass_kg REAL,
            height_mm REAL, cog_height_mm REAL, neutral_bias REAL,
            bias_mean REAL, bias_std REAL, bias_source TEXT)""")
        c.execute("INSERT INTO riders (id, created_at, name, mass_kg, "
                  "neutral_bias) VALUES ('old', 0, 'Caz', 92.4, 0.386)")
    riders.init_db(db)
    riders.init_db(db)                     # idempotent
    riders.update_rider("old", {"forward_bias": 0.6, "back_bias": 0.3}, db)
    r = riders.get_rider("old", db)
    assert (r["name"], r["neutral_bias"]) == ("Caz", 0.386)
    assert (r["forward_bias"], r["back_bias"]) == (0.6, 0.3)
