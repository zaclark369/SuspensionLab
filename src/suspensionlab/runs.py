"""Run log — saved setup snapshots + bias stats + feedback, for bracket
testing and side-by-side compare.

Same stdlib-sqlite3 store as jobs.py (reuses its connection helper + DB file).
A run row keeps the full settings/result JSON for the compare diff, plus a few
denormalized columns for the list view.

Two kinds of setting live on a row and must not be confused:

- `front_psi` / `rear_psi` / `spacers_cc` / `result_json` — what the engine
  **recommended**, copied out of the recommendation at save time.
- `actual_json` — what the rider **actually dialed in**, typed afterwards.

The delta between them is the point of bracket testing. `laps_json` /
`activity_start` hold the lap markers from a head unit's activity export, so
a setting change can be pinned to a point in the ride.
"""
from __future__ import annotations

import json
import time
from uuid import uuid4

from .jobs import _connect

# Columns added after the table shipped. CREATE TABLE IF NOT EXISTS is a no-op
# on an existing DB, so these have to be ALTERed in — see _migrate().
ADDED_COLUMNS = {
    "actual_json": "TEXT",     # what the rider actually dialed in
    "laps_json": "TEXT",       # lap markers from an activity export
    "activity_start": "REAL",  # that activity's start, for idempotent re-import
    "bike_id": "TEXT",         # FK-ish to garage bikes; name column stays too
}


def _migrate(c) -> None:
    """Add any missing columns to an existing runs table.

    Raw SQL rather than an ORM/migration framework: one table, additive-only
    changes, and ALTER TABLE ADD COLUMN is the whole vocabulary needed. Safe to
    run repeatedly — existing columns are skipped, no data is rewritten.
    """
    have = {r["name"] for r in c.execute("PRAGMA table_info(runs)")}
    for name, sql_type in ADDED_COLUMNS.items():
        if name not in have:
            c.execute(f"ALTER TABLE runs ADD COLUMN {name} {sql_type}")


def init_db(db_path: str | None = None) -> None:
    with _connect(db_path) as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY,
                created_at REAL NOT NULL,
                bike_name TEXT,
                rider_name TEXT,
                front_psi REAL,
                rear_psi REAL,
                spacers_cc REAL,
                bias_mean REAL,
                bias_std REAL,
                note TEXT,
                tags TEXT,
                settings_json TEXT,
                result_json TEXT,
                rider_id TEXT,
                actual_json TEXT,
                laps_json TEXT,
                activity_start REAL,
                bike_id TEXT)""")
        _migrate(c)


def create_run(payload: dict, db_path: str | None = None) -> str:
    run_id = uuid4().hex
    result = payload.get("result") or {}
    setup = result.get("setup") or {}
    with _connect(db_path) as c:
        c.execute(
            """INSERT INTO runs (id, created_at, bike_name, rider_name,
                   front_psi, rear_psi, spacers_cc, bias_mean, bias_std,
                   note, tags, settings_json, result_json, rider_id, bike_id)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (run_id, time.time(), payload.get("bike_name"),
             payload.get("rider_name"), setup.get("front_pressure_psi"),
             setup.get("rear_pressure_psi"), result.get("volume_spacers_cc"),
             payload.get("bias_mean"), payload.get("bias_std"),
             payload.get("note", ""), json.dumps(payload.get("tags", [])),
             json.dumps(payload.get("settings") or {}),
             json.dumps(result), payload.get("rider_id"),
             payload.get("bike_id")))
    return run_id


def set_actual(run_id: str, actual: dict, db_path: str | None = None) -> bool:
    """Record what the rider actually dialed in. False if no such run."""
    with _connect(db_path) as c:
        cur = c.execute("UPDATE runs SET actual_json = ? WHERE id = ?",
                        (json.dumps(actual), run_id))
    return cur.rowcount > 0


def set_laps(run_id: str, laps: list[dict], activity_start: float,
             db_path: str | None = None) -> bool:
    """Attach an activity's lap markers. Replaces any already there, so
    re-importing the same export doesn't accumulate duplicates."""
    with _connect(db_path) as c:
        cur = c.execute(
            "UPDATE runs SET laps_json = ?, activity_start = ? WHERE id = ?",
            (json.dumps(laps), activity_start, run_id))
    return cur.rowcount > 0


def list_runs(db_path: str | None = None) -> list[dict]:
    with _connect(db_path) as c:
        rows = c.execute(
            """SELECT id, created_at, bike_name, rider_name, front_psi,
                   rear_psi, spacers_cc, bias_mean, bias_std, note, tags
               FROM runs
               -- rowid breaks the tie: two runs saved in the same clock tick
               -- would otherwise come back in arbitrary order.
               ORDER BY created_at DESC, rowid DESC""").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["tags"] = json.loads(d["tags"]) if d["tags"] else []
        out.append(d)
    return out


def get_run(run_id: str, db_path: str | None = None) -> dict | None:
    with _connect(db_path) as c:
        row = c.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["tags"] = json.loads(d["tags"]) if d["tags"] else []
    d["settings"] = json.loads(d["settings_json"]) if d["settings_json"] else {}
    d["result"] = json.loads(d["result_json"]) if d["result_json"] else {}
    d["actual"] = json.loads(d["actual_json"]) if d["actual_json"] else {}
    d["laps"] = json.loads(d["laps_json"]) if d["laps_json"] else []
    del d["settings_json"], d["result_json"], d["actual_json"], d["laps_json"]
    return d


def delete_run(run_id: str, db_path: str | None = None) -> None:
    with _connect(db_path) as c:
        c.execute("DELETE FROM runs WHERE id = ?", (run_id,))


# ---- backup -----------------------------------------------------------
# Runs are the one store holding hand-typed field data, and .data/ is
# gitignored, so they need to travel in garage-export like bikes and riders.

def export_runs(db_path: str | None = None) -> list[dict]:
    """Every run, fully decoded — feeds garage.export_all().

    init_db first: a caller exporting a garage-only DB shouldn't have to know
    the run log exists to back it up.
    """
    init_db(db_path)
    return [get_run(r["id"], db_path) for r in list_runs(db_path)]


def restore_runs(rows: list[dict], db_path: str | None = None) -> int:
    """Load runs back, keeping their original ids and timestamps.

    Matched on id, not name: a run is an event, so a colliding id means the
    same run and is skipped rather than duplicated. Bikes upsert by name
    because they're named things you keep editing; runs are not.
    """
    init_db(db_path)
    restored = 0
    with _connect(db_path) as c:
        have = {r["id"] for r in c.execute("SELECT id FROM runs")}
        for r in rows:
            if r["id"] in have:
                continue
            c.execute(
                """INSERT INTO runs (id, created_at, bike_name, rider_name,
                       front_psi, rear_psi, spacers_cc, bias_mean, bias_std,
                       note, tags, settings_json, result_json, rider_id,
                       bike_id, actual_json, laps_json, activity_start)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (r["id"], r["created_at"], r.get("bike_name"),
                 r.get("rider_name"), r.get("front_psi"), r.get("rear_psi"),
                 r.get("spacers_cc"), r.get("bias_mean"), r.get("bias_std"),
                 r.get("note", ""), json.dumps(r.get("tags", [])),
                 json.dumps(r.get("settings") or {}),
                 json.dumps(r.get("result") or {}), r.get("rider_id"),
                 r.get("bike_id"), json.dumps(r.get("actual") or {}),
                 json.dumps(r.get("laps") or []), r.get("activity_start")))
            restored += 1
    return restored
