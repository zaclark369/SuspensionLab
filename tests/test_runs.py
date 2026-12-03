"""Run-log store + endpoint tests."""
import pytest

from suspensionlab import runs

SAMPLE = {
    "bike_name": "Spire", "rider_name": "Caz",
    "settings": {"gradient_pct": 12, "rider": {"mass_kg": 80}},
    "result": {"setup": {"front_pressure_psi": 71.9, "rear_pressure_psi": 175.3},
               "volume_spacers_cc": 0.0},
    "bias_mean": 0.44, "bias_std": 0.03,
    "note": "balanced, a touch harsh up front", "tags": ["harsh", "balanced"],
}


def test_create_list_get_delete(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    runs.init_db(db)

    rid = runs.create_run(SAMPLE, db)
    listed = runs.list_runs(db)
    assert len(listed) == 1
    row = listed[0]
    assert row["bike_name"] == "Spire"
    assert row["front_psi"] == 71.9 and row["spacers_cc"] == 0.0
    assert row["tags"] == ["harsh", "balanced"]

    full = runs.get_run(rid, db)
    assert full["settings"]["gradient_pct"] == 12
    assert full["result"]["setup"]["rear_pressure_psi"] == 175.3
    assert "settings_json" not in full  # unpacked

    runs.delete_run(rid, db)
    assert runs.list_runs(db) == []
    assert runs.get_run(rid, db) is None


def test_list_orders_newest_first(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    runs.init_db(db)
    a = runs.create_run({**SAMPLE, "note": "first"}, db)
    b = runs.create_run({**SAMPLE, "note": "second"}, db)
    ids = [r["id"] for r in runs.list_runs(db)]
    assert ids.index(b) < ids.index(a)  # newest first


def test_runs_endpoints(tmp_path, monkeypatch):
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr("suspensionlab.jobs.DB_PATH", db)
    runs.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)

    rid = client.post("/api/runs", json=SAMPLE).json()["id"]
    assert any(r["id"] == rid for r in client.get("/api/runs").json())
    assert client.get(f"/api/runs/{rid}").json()["bike_name"] == "Spire"
    assert client.get("/api/runs/nope").status_code == 404
    assert client.delete(f"/api/runs/{rid}").json()["deleted"] == rid
    assert client.get("/api/runs").json() == []


TCX = b"""<?xml version="1.0" encoding="UTF-8"?>
<TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2">
  <Activities><Activity Sport="Biking">
    <Id>2026-08-05T17:00:00.000Z</Id>
    <Lap StartTime="2026-08-05T17:00:00.000Z">
      <TotalTimeSeconds>300.0</TotalTimeSeconds>
      <DistanceMeters>1200.5</DistanceMeters>
    </Lap>
    <Lap StartTime="2026-08-05T17:05:00.000Z">
      <TotalTimeSeconds>240.0</TotalTimeSeconds>
      <DistanceMeters>980.0</DistanceMeters>
    </Lap>
  </Activity></Activities>
</TrainingCenterDatabase>
"""


def test_actual_and_activity_endpoints(tmp_path, monkeypatch):
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr("suspensionlab.jobs.DB_PATH", db)
    monkeypatch.setattr("suspensionlab.jobs.DATA_DIR", str(tmp_path))
    runs.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)
    rid = client.post("/api/runs", json=SAMPLE).json()["id"]

    # What the rider actually dialed in, distinct from the recommendation.
    r = client.put(f"/api/runs/{rid}/actual", json={
        "front_psi": 78.0,
        "fork_damper": {"name": "Zeb Charger 2", "lsc": 8},
    })
    assert r.status_code == 200
    assert r.json()["actual"]["front_psi"] == 78.0
    assert r.json()["front_psi"] == 71.9          # recommendation intact
    assert client.put("/api/runs/nope/actual", json={}).status_code == 404

    # Lap markers from a head unit export.
    up = {"file": ("ride.tcx", TCX, "application/xml")}
    r = client.post(f"/api/runs/{rid}/activity", files=up)
    assert r.status_code == 200
    assert [lap["index"] for lap in r.json()["laps"]] == [1, 2]
    assert r.json()["laps"][1]["offset_s"] == 300.0

    # Re-importing the same export replaces, never accumulates.
    client.post(f"/api/runs/{rid}/activity",
                files={"file": ("ride.tcx", TCX, "application/xml")})
    assert len(client.get(f"/api/runs/{rid}").json()["laps"]) == 2

    # A GPX (no <Lap>) is the likely mistake, and must say so.
    bad = {"file": ("ride.gpx", b"<gpx><trk/></gpx>", "application/xml")}
    r = client.post(f"/api/runs/{rid}/activity", files=bad)
    assert r.status_code == 400 and "TCX" in r.json()["detail"]


def test_migration_adds_columns_without_losing_rows(tmp_path):
    """An existing DB predating the new columns must gain them, keep its rows,
    and survive init_db running again."""
    import sqlite3

    db = str(tmp_path / "jobs.sqlite")
    # The table exactly as it shipped, before actual_json et al.
    old = """CREATE TABLE runs (
        id TEXT PRIMARY KEY, created_at REAL NOT NULL, bike_name TEXT,
        rider_name TEXT, front_psi REAL, rear_psi REAL, spacers_cc REAL,
        bias_mean REAL, bias_std REAL, note TEXT, tags TEXT,
        settings_json TEXT, result_json TEXT, rider_id TEXT)"""
    with sqlite3.connect(db) as c:
        c.execute(old)
        c.execute("INSERT INTO runs (id, created_at, bike_name) VALUES (?,?,?)",
                  ("legacy", 1.0, "Meta TR"))

    runs.init_db(db)
    runs.init_db(db)  # idempotent

    with sqlite3.connect(db) as c:
        cols = {r[1] for r in c.execute("PRAGMA table_info(runs)")}
        assert {"actual_json", "laps_json", "activity_start",
                "bike_id"} <= cols
        assert c.execute("SELECT count(*) FROM runs").fetchone()[0] == 1

    survivor = runs.get_run("legacy", db)
    assert survivor["bike_name"] == "Meta TR"
    assert survivor["actual"] == {} and survivor["laps"] == []


def test_actual_settings_are_separate_from_the_recommendation(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    runs.init_db(db)
    rid = runs.create_run(SAMPLE, db)

    assert runs.get_run(rid, db)["actual"] == {}

    actual = {"front_psi": 78.0, "rear_psi": 215.0,
              "fork_damper": {"name": "Zeb Charger 2", "lsc": 8, "hsc": 3}}
    assert runs.set_actual(rid, actual, db) is True

    row = runs.get_run(rid, db)
    assert row["actual"]["front_psi"] == 78.0
    assert row["actual"]["fork_damper"]["lsc"] == 8
    # The recommendation is untouched — the delta is the whole point.
    assert row["front_psi"] == 71.9

    assert runs.set_actual("nope", actual, db) is False


def test_set_laps_replaces_rather_than_accumulates(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    runs.init_db(db)
    rid = runs.create_run(SAMPLE, db)

    laps = [{"index": 1, "elapsed_s": 300.0}, {"index": 2, "elapsed_s": 240.0}]
    runs.set_laps(rid, laps, 1000.0, db)
    runs.set_laps(rid, laps, 1000.0, db)  # same export again

    row = runs.get_run(rid, db)
    assert len(row["laps"]) == 2
    assert row["activity_start"] == 1000.0
