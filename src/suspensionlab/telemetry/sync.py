"""Optional telemetry: map bias data onto track position.

Camera-agnostic: takes any GPX track. DJI/Insta360/GoPro users can export
GPX from their apps. A run is a dict of equal-length numpy arrays keyed by
column name: `t`, `bias`, and `lat`/`lon`/`ele` when GPS was merged.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime

import numpy as np


def _unix(iso: str) -> float:
    # Python 3.10's fromisoformat rejects a trailing "Z".
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def load_gpx(path: str) -> dict[str, np.ndarray]:
    ns = {"g": "http://www.topografix.com/GPX/1/1"}
    root = ET.parse(path).getroot()
    t, lat, lon, ele = [], [], [], []
    for pt in root.iterfind(".//g:trkpt", ns):
        e, tm = pt.find("g:ele", ns), pt.find("g:time", ns)
        t.append(_unix(tm.text) if tm is not None else np.nan)
        lat.append(float(pt.get("lat")))
        lon.append(float(pt.get("lon")))
        ele.append(float(e.text) if e is not None else np.nan)
    t = np.array(t)
    return {"t": t - t[0], "lat": np.array(lat), "lon": np.array(lon),
            "ele": np.array(ele)}


def load_tcx(path: str) -> tuple[list[dict], float]:
    """Read the lap markers out of a Garmin TCX export.

    Returns `(laps, activity_start)`, where `activity_start` is a Unix
    timestamp and each lap is `{index, start_time, offset_s, elapsed_s,
    distance_m}`. `offset_s` is seconds from the start of the activity —
    the number you read off to say which part of the ride a lap covers.

    TCX rather than GPX because GPX has no lap element: a GPX export is
    trackpoints only, so lap-button presses simply aren't in it. Trackpoints
    are deliberately not read here; nothing draws them yet.
    """
    ns = {"t": "http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2"}
    root = ET.parse(path).getroot()

    laps = []
    for i, lap in enumerate(root.iterfind(".//t:Lap", ns), 1):
        total = lap.find("t:TotalTimeSeconds", ns)
        dist = lap.find("t:DistanceMeters", ns)
        laps.append({
            "index": i,
            "start_time": lap.get("StartTime"),
            "elapsed_s": float(total.text) if total is not None else None,
            "distance_m": float(dist.text) if dist is not None else None,
        })
    if not laps:
        # No path in the message: callers know the filename the user chose,
        # and ours is an internal upload path they'd only find confusing.
        raise ValueError("no <Lap> elements — not a TCX activity?")

    # Prefer the activity's own Id (its start instant); fall back to lap 1.
    aid = root.find(".//t:Activity/t:Id", ns)
    start = _unix(aid.text if aid is not None else laps[0]["start_time"])
    for lap in laps:
        lap["offset_s"] = (_unix(lap["start_time"]) - start
                           if lap["start_time"] else None)
    return laps, start


def sync(bias_ts: np.ndarray, bias: np.ndarray,
         gps: dict[str, np.ndarray] | None = None) -> dict[str, np.ndarray]:
    """Merge bias series with optional GPS on the video clock."""
    run = {"t": np.asarray(bias_ts, float), "bias": np.asarray(bias, float)}
    for col in ("lat", "lon", "ele"):
        if gps is not None and col in gps:
            run[col] = np.interp(run["t"], gps["t"], gps[col])
    return run


def sections(run: dict[str, np.ndarray], n: int = 4) -> list[dict]:
    """Split the run into n equal-time sections, mean and std of bias each.
    Empty sections are skipped."""
    t, b = run["t"], run["bias"]
    edges = np.linspace(t.min(), t.max(), n + 1)[1:-1]
    which = np.searchsorted(edges, t, side="left")
    out = []
    for i in range(n):
        s = b[which == i]
        if len(s):
            out.append({"section": i + 1, "mean": float(s.mean()),
                        "std": float(s.std(ddof=1)) if len(s) > 1 else 0.0})
    return out
