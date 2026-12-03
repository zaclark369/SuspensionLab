"""Rider profiles — the persistence Phase 3 ("blind theory application")
needs.

A rider profile is body stats plus, once a run has been analysed, a measured
fore-aft bias. That profile can then be applied to *any* bike config, which is
the article's cross-bike transfer: measure how you ride once, and carry it to
a bike you've never set up.

Same stdlib-sqlite3 store as jobs/runs/garage. Bias is stored as summary stats
(mean + sigma) because that's all the engine consumes — see the note in
api.py about not fabricating sample series.
"""
from __future__ import annotations

import time
from uuid import uuid4

from .jobs import _connect

# Columns added after the table first shipped; init_db adds any missing ones.
ADDED_COLUMNS = {"forward_bias": "REAL", "back_bias": "REAL"}


def init_db(db_path: str | None = None) -> None:
    with _connect(db_path) as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS riders (
                id TEXT PRIMARY KEY,
                created_at REAL NOT NULL,
                name TEXT NOT NULL,
                mass_kg REAL,
                height_mm REAL,
                cog_height_mm REAL,
                neutral_bias REAL,
                bias_mean REAL,
                bias_std REAL,
                bias_source TEXT)""")
        have = {row[1] for row in c.execute("PRAGMA table_info(riders)")}
        for name, sql_type in ADDED_COLUMNS.items():
            if name not in have:
                c.execute(f"ALTER TABLE riders ADD COLUMN {name} {sql_type}")


def save_rider(payload: dict, db_path: str | None = None) -> str:
    rider_id = uuid4().hex
    with _connect(db_path) as c:
        c.execute(
            """INSERT INTO riders (id, created_at, name, mass_kg, height_mm,
                   cog_height_mm, neutral_bias, bias_mean, bias_std,
                   bias_source, forward_bias, back_bias)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (rider_id, time.time(), payload.get("name", "rider"),
             payload.get("mass_kg"), payload.get("height_mm"),
             payload.get("cog_height_mm"), payload.get("neutral_bias"),
             payload.get("bias_mean"), payload.get("bias_std"),
             payload.get("bias_source"), payload.get("forward_bias"),
             payload.get("back_bias")))
    return rider_id


def list_riders(db_path: str | None = None) -> list[dict]:
    with _connect(db_path) as c:
        rows = c.execute(
            "SELECT * FROM riders ORDER BY created_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_rider(rider_id: str, db_path: str | None = None) -> dict | None:
    with _connect(db_path) as c:
        row = c.execute("SELECT * FROM riders WHERE id = ?",
                        (rider_id,)).fetchone()
    return dict(row) if row else None


def set_bias_profile(rider_id: str, mean: float, std: float,
                     source: str = "measured",
                     db_path: str | None = None) -> None:
    """Attach a measured DYNAMIC bias profile (mean + spread from a run) —
    this is what gets transferred to other bikes."""
    with _connect(db_path) as c:
        c.execute("UPDATE riders SET bias_mean = ?, bias_std = ?, "
                  "bias_source = ? WHERE id = ?",
                  (mean, std, source, rider_id))


# Fields a caller may change after creation. `neutral_bias` is the STATIC
# baseline — that's what two scales measure, as opposed to the dynamic
# mean/spread a run gives.
EDITABLE = ("name", "mass_kg", "height_mm", "cog_height_mm", "neutral_bias",
            "forward_bias", "back_bias")


def update_rider(rider_id: str, fields: dict,
                 db_path: str | None = None) -> dict | None:
    """Patch a rider's stats. Unknown/None fields are ignored."""
    patch = {k: v for k, v in fields.items()
             if k in EDITABLE and v is not None}
    if patch:
        cols = ", ".join(f"{k} = ?" for k in patch)
        with _connect(db_path) as c:
            c.execute(f"UPDATE riders SET {cols} WHERE id = ?",
                      (*patch.values(), rider_id))
    return get_rider(rider_id, db_path)


def delete_rider(rider_id: str, db_path: str | None = None) -> None:
    with _connect(db_path) as c:
        c.execute("DELETE FROM riders WHERE id = ?", (rider_id,))


def apply_to_config(rider: dict, config: dict) -> dict:
    """Transfer a rider (stats + measured bias) onto any bike config.

    Returns a new SetupRequest-shaped dict — the caller can feed it straight
    to /api/recommend. Bike geometry/springs are untouched: only who's riding
    it and how they're measured to sit on it.
    """
    out = dict(config)
    out["rider"] = {
        **config.get("rider", {}),
        "name": rider["name"],
        "mass_kg": rider["mass_kg"],
        "height_mm": rider["height_mm"],
        "cog_height_mm": rider["cog_height_mm"],
        "neutral_bias": rider["neutral_bias"],
        "forward_bias": rider.get("forward_bias"),
        "back_bias": rider.get("back_bias"),
    }
    if rider.get("bias_mean") is not None:
        out["measured_bias_mean"] = rider["bias_mean"]
        out["measured_bias_std"] = rider.get("bias_std") or 0.0
    return out
