"""Background video-analysis jobs — a tiny SQLite-backed store.

Stdlib `sqlite3`, one table, single local user (no ORM: SQLModel would be
overkill for this). The analysis step (`analyze_run`) lazy-imports the vision
stack and is swappable, so the job flow is testable without MediaPipe.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from uuid import uuid4

DATA_DIR = os.environ.get("SUSPENSIONLAB_DATA", ".data")
DB_PATH = os.environ.get("SUSPENSIONLAB_DB", os.path.join(DATA_DIR, "jobs.sqlite"))


def _connect(db_path: str | None = None) -> sqlite3.Connection:
    path = db_path or DB_PATH
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | None = None) -> None:
    with _connect(db_path) as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                frames_done INTEGER NOT NULL DEFAULT 0,
                frames_total INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                rider_id TEXT,
                result_json TEXT,
                error TEXT)""")


def create_job(db_path: str | None = None, rider_id: str | None = None) -> str:
    job_id = uuid4().hex
    with _connect(db_path) as c:
        c.execute("INSERT INTO jobs (id, status, created_at, rider_id) "
                  "VALUES (?, ?, ?, ?)",
                  (job_id, "queued", time.time(), rider_id))
    return job_id


def get_job(job_id: str, db_path: str | None = None) -> dict | None:
    with _connect(db_path) as c:
        row = c.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["result"] = json.loads(d.pop("result_json")) if d["result_json"] else None
    return d


def _update(job_id: str, db_path: str | None = None, **fields) -> None:
    cols = ", ".join(f"{k} = ?" for k in fields)
    with _connect(db_path) as c:
        c.execute(f"UPDATE jobs SET {cols} WHERE id = ?",
                  (*fields.values(), job_id))


def run_job(job_id: str, paths: dict, *, neutral_bias: float = 0.42,
            forward_bias: float | None = None, back_bias: float | None = None,
            sample_fps: float = 10.0, db_path: str | None = None) -> None:
    """BackgroundTask target: run the analyzer, persisting progress + result.
    Any failure is recorded on the job rather than raised (nothing awaits it)."""
    def on_progress(done: int, total: int) -> None:
        _update(job_id, db_path, status="running",
                frames_done=done, frames_total=total)
    try:
        _update(job_id, db_path, status="running")
        result = analyze_run(paths, neutral_bias=neutral_bias,
                             forward_bias=forward_bias, back_bias=back_bias,
                             sample_fps=sample_fps, on_progress=on_progress)
        _update(job_id, db_path, status="done", result_json=json.dumps(result))
    except Exception as e:  # noqa: BLE001 — surface any failure to the client
        _update(job_id, db_path, status="error", error=str(e))


def analyze_run(paths: dict, *, neutral_bias: float, sample_fps: float,
                on_progress, forward_bias: float | None = None,
                back_bias: float | None = None) -> dict:
    """Real pipeline: pose -> bias -> optional GPX sections. Lazy-imports the
    vision stack so importing this module never requires MediaPipe. Reuses the
    existing vision/telemetry code — this is just orchestration."""
    import math

    from .vision.bias import bias_from_track, calibrate
    from .vision.pose import extract_pose

    cal = extract_pose(paths["calibration"], sample_fps)
    scale, offset = calibrate(cal, neutral_bias, forward_bias, back_bias)
    run = extract_pose(paths["run"], sample_fps)
    n = len(run.timestamps_s)
    on_progress(n, n)  # coarse for now; per-frame progress is a later refinement
    bias = bias_from_track(run, scale, offset)
    if not math.isfinite(bias.mean):
        # All-NaN => no rider tracked in the clip. Fail loudly rather than
        # emit NaN (invalid JSON that would break the dashboard).
        raise ValueError("No rider detected — check framing, lighting, and "
                         "that you're in frame for both clips.")

    out = {
        "bias_mean": bias.mean,
        "bias_std": bias.std,
        "bias": [[float(t), float(b)]
                 for t, b in zip(bias.timestamps_s, bias.bias, strict=True)],
    }
    if paths.get("gpx"):
        from .telemetry.sync import load_gpx, sync
        synced = sync(bias.timestamps_s, bias.bias, load_gpx(paths["gpx"]))
        out["sections"] = [
            {"section": int(i), "mean": float(r["mean"]), "std": float(r["std"])}
            for i, r in synced.sections(4).iterrows()]
        df = synced.df
        if "lat" in df and "lon" in df:
            out["track"] = [[float(lon), float(lat), float(b)] for lon, lat, b
                            in zip(df["lon"], df["lat"], df["bias"], strict=True)]
    return out
