"""Telemetry sync tests: GPX parse + bias/GPS merge + sectioning.

Pure numpy/pandas path (telemetry/sync.py) — no MediaPipe needed.
"""
import numpy as np

from suspensionlab.telemetry.sync import load_gpx, sync

GPX = """<?xml version="1.0"?>
<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1">
 <trk><trkseg>
  <trkpt lat="47.0000" lon="-121.0000"><ele>1000.0</ele><time>2026-07-17T10:00:00Z</time></trkpt>
  <trkpt lat="47.0010" lon="-121.0010"><ele>1010.0</ele><time>2026-07-17T10:00:10Z</time></trkpt>
  <trkpt lat="47.0020" lon="-121.0020"><ele>1020.0</ele><time>2026-07-17T10:00:20Z</time></trkpt>
  <trkpt lat="47.0030" lon="-121.0030"><ele>1030.0</ele><time>2026-07-17T10:00:30Z</time></trkpt>
 </trkseg></trk>
</gpx>
"""


def test_load_gpx(tmp_path):
    p = tmp_path / "run.gpx"
    p.write_text(GPX)
    df = load_gpx(str(p))
    assert list(df["t"]) == [0.0, 10.0, 20.0, 30.0]     # seconds from start
    assert df["lat"].iloc[0] == 47.0 and df["ele"].iloc[-1] == 1030.0


def test_sync_without_gps():
    ts = np.linspace(0, 30, 31)
    bias = 0.42 + 0.05 * np.sin(ts)
    run = sync(ts, bias)
    assert list(run.df.columns) == ["t", "bias"]
    assert len(run.df) == 31


def test_sync_with_gps_interpolates(tmp_path):
    p = tmp_path / "run.gpx"
    p.write_text(GPX)
    gps = load_gpx(str(p))
    ts = np.linspace(0, 30, 31)
    bias = 0.42 + 0.05 * np.sin(ts)
    run = sync(ts, bias, gps)
    for col in ("lat", "lon", "ele"):
        assert col in run.df.columns
    # ele climbs 1000->1030 linearly; midpoint (t=15) ~ 1015
    mid = run.df.loc[run.df["t"].sub(15).abs().idxmin()]
    assert abs(mid["ele"] - 1015.0) < 1.0


def test_sections_splits_run(tmp_path):
    ts = np.linspace(0, 30, 60)
    bias = 0.42 + 0.05 * np.sin(ts)
    sec = sync(ts, bias).sections(4)
    assert len(sec) == 4
    assert {"mean", "std"} <= set(sec.columns)
