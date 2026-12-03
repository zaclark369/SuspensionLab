"""Garage idempotency + backup round-trip.

The DB lives in a gitignored .data/ dir, so anything created in the dashboard
has no history — these are the safety net.
"""
from suspensionlab import garage, riders

CONFIG = {
    "bike": {"name": "Spire", "front_travel_mm": 170, "rear_travel_mm": 170},
    "rider": {"name": "Caz", "mass_kg": 80},
    "fork_damper": "rockshox-charger2",
    "shock_spring": {"rate_n_per_mm": 96.3, "stroke_mm": 60},
}


def test_replace_updates_instead_of_duplicating(tmp_path):
    """Re-importing a YAML config must not pile up copies — the original bug."""
    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)

    first = garage.save_bike("Spire", CONFIG, db, replace=True)
    again = garage.save_bike("Spire", {**CONFIG, "gradient_pct": 20}, db,
                             replace=True)
    assert first == again
    assert len(garage.list_bikes(db)) == 1
    # ...and the update actually took.
    assert garage.get_bike(first, db)["config"]["gradient_pct"] == 20


def test_without_replace_a_second_copy_is_added(tmp_path):
    """The dashboard's save keeps insert semantics: naming it means 'add'."""
    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)
    garage.save_bike("Spire", CONFIG, db)
    garage.save_bike("Spire", CONFIG, db)
    assert len(garage.list_bikes(db)) == 2


def test_find_by_name(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)
    assert garage.find_by_name("Spire", db) is None
    garage.save_bike("Spire", CONFIG, db)
    assert garage.find_by_name("Spire", db)["name"] == "Spire"


def test_export_restore_round_trip(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)
    riders.init_db(db)
    garage.save_bike("Dreadnought", CONFIG, db)
    rid = riders.save_rider({"name": "Caz", "mass_kg": 80, "height_mm": 1780,
                             "cog_height_mm": 1000, "neutral_bias": 0.42}, db)
    riders.set_bias_profile(rid, 0.52, 0.03, db_path=db)

    snapshot = garage.export_all(db)
    assert len(snapshot["bikes"]) == 1 and len(snapshot["riders"]) == 1

    # Wipe as if .data/ were lost.
    for b in garage.list_bikes(db):
        garage.delete_bike(b["id"], db)
    for r in riders.list_riders(db):
        riders.delete_rider(r["id"], db)
    assert garage.list_bikes(db) == []

    n_bikes, n_riders, _ = garage.restore_all(snapshot, db)
    assert (n_bikes, n_riders) == (1, 1)

    bike = garage.list_bikes(db)[0]
    cfg = garage.get_bike(bike["id"], db)["config"]
    assert cfg["shock_spring"]["rate_n_per_mm"] == 96.3   # coil survived
    rider = riders.list_riders(db)[0]
    assert rider["bias_mean"] == 0.52 and rider["bias_std"] == 0.03


def test_runs_survive_a_backup_round_trip(tmp_path):
    """The run log is where hand-typed field data lives and .data/ is
    gitignored, so it has to travel in the backup."""
    from suspensionlab import runs

    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)
    riders.init_db(db)
    runs.init_db(db)

    rid = runs.create_run({
        "bike_name": "Spire", "rider_name": "Caz",
        "result": {"setup": {"front_pressure_psi": 71.9}},
        "note": "third lap felt harsh", "tags": ["harsh"],
    }, db)
    runs.set_actual(rid, {"front_psi": 78.0,
                          "fork_damper": {"name": "Zeb", "lsc": 8}}, db)
    runs.set_laps(rid, [{"index": 1, "elapsed_s": 300.0}], 1000.0, db)

    snapshot = garage.export_all(db)
    assert snapshot["version"] == 2 and len(snapshot["runs"]) == 1

    runs.delete_run(rid, db)          # as if .data/ were lost
    assert runs.list_runs(db) == []

    _, _, n_runs = garage.restore_all(snapshot, db)
    assert n_runs == 1

    back = runs.get_run(rid, db)      # same id, not a fresh one
    assert back["note"] == "third lap felt harsh"
    assert back["actual"]["front_psi"] == 78.0
    assert back["actual"]["fork_damper"]["lsc"] == 8
    assert back["laps"][0]["elapsed_s"] == 300.0

    # Restoring again must not duplicate the run.
    assert garage.restore_all(snapshot, db)[2] == 0
    assert len(runs.list_runs(db)) == 1


def test_version_1_backup_still_restores(tmp_path):
    """Old garage-backup.json files predate `runs` and must keep working."""
    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)
    riders.init_db(db)

    v1 = {"version": 1,
          "bikes": [{"name": "Spire", "config": CONFIG}],
          "riders": [{"name": "Caz", "mass_kg": 80}]}
    n_bikes, n_riders, n_runs = garage.restore_all(v1, db)
    assert (n_bikes, n_riders, n_runs) == (1, 1, 0)
    assert garage.find_by_name("Spire", db) is not None


def test_restore_is_itself_idempotent(tmp_path):
    """Restoring twice shouldn't double anything."""
    db = str(tmp_path / "jobs.sqlite")
    garage.init_db(db)
    riders.init_db(db)
    garage.save_bike("Dreadnought", CONFIG, db)
    riders.save_rider({"name": "Caz", "mass_kg": 80}, db)

    snap = garage.export_all(db)
    garage.restore_all(snap, db)
    garage.restore_all(snap, db)
    assert len(garage.list_bikes(db)) == 1
    assert len(riders.list_riders(db)) == 1
