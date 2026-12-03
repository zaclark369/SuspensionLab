"""Job-layer tests: SQLite state machine + injectable analyzer.

The analysis step is faked (monkeypatched), so these run on any venv without
MediaPipe. The direct-unit tests cover the state machine; the TestClient test
covers the upload -> background -> poll wiring (skips if httpx is absent).
"""
import pytest

from suspensionlab import jobs


def _fake_ok(paths, *, neutral_bias, sample_fps, on_progress, **_):
    on_progress(5, 10)
    on_progress(10, 10)
    return {"bias_mean": 0.44, "bias_std": 0.03, "bias": [[0.0, 0.44]]}


def test_job_lifecycle(tmp_path, monkeypatch):
    db = str(tmp_path / "jobs.sqlite")
    jobs.init_db(db)
    monkeypatch.setattr(jobs, "analyze_run", _fake_ok)

    jid = jobs.create_job(db)
    assert jobs.get_job(jid, db)["status"] == "queued"

    jobs.run_job(jid, {"run": "r", "calibration": "c"}, db_path=db,
                 neutral_bias=0.42)
    job = jobs.get_job(jid, db)
    assert job["status"] == "done"
    assert job["frames_done"] == 10 and job["frames_total"] == 10
    assert job["result"]["bias_mean"] == 0.44
    assert job["error"] is None


def test_job_records_analyzer_error(tmp_path, monkeypatch):
    db = str(tmp_path / "jobs.sqlite")
    jobs.init_db(db)

    def boom(paths, **_):
        raise RuntimeError("decode failed")
    monkeypatch.setattr(jobs, "analyze_run", boom)

    jid = jobs.create_job(db)
    jobs.run_job(jid, {"run": "r", "calibration": "c"}, db_path=db)
    job = jobs.get_job(jid, db)
    assert job["status"] == "error"
    assert "decode failed" in job["error"]
    assert job["result"] is None


def test_get_missing_job(tmp_path):
    db = str(tmp_path / "jobs.sqlite")
    jobs.init_db(db)
    assert jobs.get_job("does-not-exist", db) is None


def test_analyze_run_rejects_undetected_rider(tmp_path, monkeypatch):
    """A clip with no trackable rider (all-NaN pose) must fail cleanly, not
    emit NaN. Uses the real bias math with a faked all-NaN pose track — no
    MediaPipe needed."""
    import numpy as np

    from suspensionlab.vision.pose import KEYPOINTS, PoseTrack

    def all_nan_track(video_path, sample_fps, *a, **k):
        n = 20
        return PoseTrack(
            timestamps_s=np.arange(n, dtype=float),
            points={k: np.full((n, 2), np.nan) for k in KEYPOINTS},
            fps=sample_fps, frame_size=(320, 240))
    monkeypatch.setattr("suspensionlab.vision.pose.extract_pose", all_nan_track)

    db = str(tmp_path / "jobs.sqlite")
    jobs.init_db(db)
    jid = jobs.create_job(db)
    jobs.run_job(jid, {"run": "r", "calibration": "c"}, db_path=db)
    job = jobs.get_job(jid, db)
    assert job["status"] == "error"
    assert "No rider detected" in job["error"]


def test_oversized_upload_is_rejected(tmp_path, monkeypatch):
    """Guard against a stray multi-GB file filling the disk."""
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    import suspensionlab.api as api

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr(jobs, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(jobs, "DB_PATH", db)
    monkeypatch.setattr(api, "MAX_UPLOAD_MB", 0.001)  # 1 KB
    jobs.init_db(db)

    client = TestClient(api.app)
    resp = client.post("/api/analyze-video", files={
        "run": ("run.mp4", b"x" * 50_000, "video/mp4"),
        "calibration": ("cal.mp4", b"x" * 10, "video/mp4"),
    })
    assert resp.status_code == 413
    assert "pre-trim" in resp.json()["detail"]
    # No partial uploads left behind.
    media = tmp_path / "media"
    assert not media.exists() or list(media.iterdir()) == []


def test_analyze_video_endpoint(tmp_path, monkeypatch):
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")  # python-multipart, for UploadFile/Form
    from fastapi.testclient import TestClient

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr(jobs, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(jobs, "DB_PATH", db)
    monkeypatch.setattr(jobs, "analyze_run", _fake_ok)
    jobs.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)

    # Starlette runs the BackgroundTask before the response returns under
    # TestClient, so the job is already done by the time we poll.
    resp = client.post("/api/analyze-video", files={
        "run": ("run.mp4", b"fake-bytes", "video/mp4"),
        "calibration": ("cal.mp4", b"fake-bytes", "video/mp4"),
    })
    assert resp.status_code == 200
    job_id = resp.json()["job_id"]

    poll = client.get(f"/api/jobs/{job_id}")
    assert poll.status_code == 200
    assert poll.json()["status"] == "done"
    assert poll.json()["result"]["bias_mean"] == 0.44

    assert client.get("/api/jobs/nope").status_code == 404


def test_measured_extremes_reach_the_analyzer(tmp_path, monkeypatch):
    """Weighed forward/back bias sent with the upload must reach calibration,
    or the camera silently keeps the assumed 0.55 / 0.25."""
    pytest.importorskip("httpx")
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient

    db = str(tmp_path / "jobs.sqlite")
    monkeypatch.setattr(jobs, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(jobs, "DB_PATH", db)
    seen = {}

    def capture(paths, **kw):
        seen.update(kw)
        return _fake_ok(paths, **kw)

    monkeypatch.setattr(jobs, "analyze_run", capture)
    jobs.init_db(db)

    from suspensionlab.api import app
    client = TestClient(app)
    files = {"run": ("run.mp4", b"x", "video/mp4"),
             "calibration": ("cal.mp4", b"x", "video/mp4")}
    client.post("/api/analyze-video", files=files,
                data={"forward_bias": "0.61", "back_bias": "0.31"})
    assert seen["forward_bias"] == 0.61 and seen["back_bias"] == 0.31

    # Out-of-range values are rejected at the boundary.
    bad = client.post("/api/analyze-video", files=files,
                      data={"forward_bias": "61"})
    assert bad.status_code == 422
