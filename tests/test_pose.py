"""Smoke test for the MediaPipe Tasks-API pose extraction.

Skips unless the vision stack is actually available — MediaPipe installs only
on the Python 3.11 venv (.venv311), and needs the pose model bundle. On the
default 3.14 venv this is skipped; run it with .venv311 to exercise the real
decode + PoseLandmarker loop.
"""
import os

import numpy as np
import pytest

pytest.importorskip("cv2")
pytest.importorskip("mediapipe")

from suspensionlab.vision.pose import _DEFAULT_MODEL, KEYPOINTS, extract_pose

_model = (os.environ.get("SUSPENSIONLAB_POSE_MODEL")
          or os.path.abspath(_DEFAULT_MODEL))
if not os.path.exists(_model):
    pytest.skip("pose model bundle not present (see models/README.md)",
                allow_module_level=True)


def test_extract_pose_runs_on_synthetic_video(tmp_path):
    import cv2
    path = str(tmp_path / "synth.mp4")
    vw = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), 30.0, (320, 240))
    rng = np.random.default_rng(0)
    for _ in range(60):
        vw.write(rng.integers(0, 255, (240, 320, 3), dtype=np.uint8))
    vw.release()

    track = extract_pose(path, sample_fps=10.0)

    # 60 frames at 30fps sampled to 10fps -> ~20 frames.
    assert len(track.timestamps_s) == 20
    assert round(track.fps, 1) == 10.0
    assert set(track.points) == set(KEYPOINTS)
    for arr in track.points.values():
        assert arr.shape == (20, 2)
    # Pure noise -> no person detected -> all NaN (loop still ran cleanly).
    assert np.isnan(track.points["left_shoulder"]).all()
