"""Garage — saved, reloadable bike configs.

A "bike" here is a named snapshot of a full Setup Lab config (the same shape
`/api/recommend` takes), so it can be loaded straight back into the dashboard.
Same stdlib-sqlite3 store as jobs.py/runs.py. Rider fields ride along inside
the config for now; a separate rider-profile table is the P2 transfer feature.
"""
from __future__ import annotations

import json
import time
from uuid import uuid4

from .jobs import _connect


def init_db(db_path: str | None = None) -> None:
    with _connect(db_path) as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS bikes (
                id TEXT PRIMARY KEY,
                created_at REAL NOT NULL,
                name TEXT NOT NULL,
                front_travel_mm REAL,
                rear_travel_mm REAL,
                fork_damper TEXT,
                shock_damper TEXT,
                config_json TEXT NOT NULL)""")


def _damper_name(value) -> str | None:
    """Summary-column label. Dampers are an inline spec now, but a legacy row
    may still hold a preset id string."""
    if isinstance(value, dict):
        return value.get("name") or "custom"
    return value


def find_by_name(name: str, db_path: str | None = None) -> dict | None:
    with _connect(db_path) as c:
        row = c.execute("SELECT * FROM bikes WHERE name = ?", (name,)).fetchone()
    return dict(row) if row else None


def save_bike(name: str, config: dict, db_path: str | None = None,
              replace: bool = False) -> str:
    """Store a bike config.

    `replace=True` updates an existing bike of the same name instead of adding
    a second one — that's what re-importing a YAML config wants, so the import
    is idempotent. The dashboard's save leaves it False, since typing a name
    there means "add this".
    """
    bike = config.get("bike") or {}
    cols = (name, bike.get("front_travel_mm"), bike.get("rear_travel_mm"),
            _damper_name(config.get("fork_damper")),
            _damper_name(config.get("shock_damper")),
            json.dumps(config))

    if replace:
        existing = find_by_name(name, db_path)
        if existing:
            with _connect(db_path) as c:
                c.execute(
                    """UPDATE bikes SET name = ?, front_travel_mm = ?,
                           rear_travel_mm = ?, fork_damper = ?,
                           shock_damper = ?, config_json = ?
                       WHERE id = ?""", (*cols, existing["id"]))
            return existing["id"]

    bike_id = uuid4().hex
    with _connect(db_path) as c:
        c.execute(
            """INSERT INTO bikes (id, created_at, name, front_travel_mm,
                   rear_travel_mm, fork_damper, shock_damper, config_json)
               VALUES (?,?,?,?,?,?,?,?)""",
            (bike_id, time.time(), *cols))
    return bike_id


def list_bikes(db_path: str | None = None) -> list[dict]:
    with _connect(db_path) as c:
        rows = c.execute(
            """SELECT id, created_at, name, front_travel_mm, rear_travel_mm,
                   fork_damper, shock_damper
               FROM bikes ORDER BY created_at DESC""").fetchall()
    return [dict(r) for r in rows]


def get_bike(bike_id: str, db_path: str | None = None) -> dict | None:
    with _connect(db_path) as c:
        row = c.execute("SELECT * FROM bikes WHERE id = ?", (bike_id,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["config"] = json.loads(d.pop("config_json"))
    return d


def delete_bike(bike_id: str, db_path: str | None = None) -> None:
    with _connect(db_path) as c:
        c.execute("DELETE FROM bikes WHERE id = ?", (bike_id,))


# ---- backup -----------------------------------------------------------
# The DB lives in a gitignored .data/ dir, so anything created or edited in the
# dashboard has no history. These give it a portable, restorable snapshot
# without machine-rewriting the annotated YAML configs.

def export_all(db_path: str | None = None) -> dict:
    """Bikes + riders + runs as a plain JSON-able dict.

    Version 2 added `runs`. A version-1 file still restores — it just has no
    runs in it.
    """
    from . import riders, runs
    return {
        "version": 2,
        "bikes": [{**b, "config": get_bike(b["id"], db_path)["config"]}
                  for b in list_bikes(db_path)],
        "riders": riders.list_riders(db_path),
        "runs": runs.export_runs(db_path),
    }


def restore_all(data: dict, db_path: str | None = None) -> tuple[int, int, int]:
    """Load a snapshot back, replacing same-named entries.

    Returns (bikes, new riders, new runs).
    """
    from . import riders, runs
    init_db(db_path)
    riders.init_db(db_path)
    runs.init_db(db_path)

    for b in data.get("bikes", []):
        save_bike(b["name"], b["config"], db_path, replace=True)

    existing = {r["name"] for r in riders.list_riders(db_path)}
    restored_riders = 0
    for r in data.get("riders", []):
        if r["name"] in existing:
            continue                      # don't duplicate riders on re-restore
        rider_id = riders.save_rider(r, db_path)
        if r.get("bias_mean") is not None:
            riders.set_bias_profile(rider_id, r["bias_mean"],
                                    r.get("bias_std") or 0.0,
                                    r.get("bias_source") or "restored", db_path)
        restored_riders += 1

    restored_runs = runs.restore_runs(data.get("runs", []), db_path)
    return len(data.get("bikes", [])), restored_riders, restored_runs
