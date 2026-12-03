"""Optional telemetry: map bias data onto track position.

Camera-agnostic: accepts any GPS track as CSV (t, lat, lon, ele) or GPX.
If footage is from a GoPro, `gopro_gpmf_to_csv` can pull embedded GPS via
the `gpmf-parser`-style python package (optional dependency: gopro2gpx or
gpmf). DJI/Insta360 users can export GPX from their apps.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class SyncedRun:
    df: pd.DataFrame  # columns: t, bias, [lat, lon, ele, speed]

    def sections(self, n: int = 4) -> pd.DataFrame:
        """Split the run into n equal-time sections, mean bias each."""
        d = self.df.copy()
        d["section"] = pd.cut(d["t"], bins=n, labels=range(1, n + 1))
        return d.groupby("section", observed=True)["bias"].agg(["mean", "std"])


def load_gpx(path: str) -> pd.DataFrame:
    import xml.etree.ElementTree as ET
    ns = {"g": "http://www.topografix.com/GPX/1/1"}
    root = ET.parse(path).getroot()
    rows = []
    for pt in root.iterfind(".//g:trkpt", ns):
        ele = pt.find("g:ele", ns)
        t = pt.find("g:time", ns)
        rows.append({
            "time": pd.to_datetime(t.text) if t is not None else None,
            "lat": float(pt.get("lat")), "lon": float(pt.get("lon")),
            "ele": float(ele.text) if ele is not None else np.nan,
        })
    df = pd.DataFrame(rows)
    df["t"] = (df["time"] - df["time"].iloc[0]).dt.total_seconds()
    return df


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
    import xml.etree.ElementTree as ET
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
    start_iso = aid.text if aid is not None else laps[0]["start_time"]
    start = pd.to_datetime(start_iso).timestamp()
    for lap in laps:
        lap["offset_s"] = (pd.to_datetime(lap["start_time"]).timestamp() - start
                           if lap["start_time"] else None)
    return laps, start


def sync(bias_ts: np.ndarray, bias: np.ndarray,
         gps: pd.DataFrame | None = None,
         video_offset_s: float = 0.0) -> SyncedRun:
    """Merge bias series with optional GPS on the video clock."""
    df = pd.DataFrame({"t": bias_ts, "bias": bias})
    if gps is not None:
        g = gps.copy()
        g["t"] = g["t"] + video_offset_s
        for col in ("lat", "lon", "ele"):
            if col in g:
                df[col] = np.interp(df["t"], g["t"], g[col])
    return SyncedRun(df)
