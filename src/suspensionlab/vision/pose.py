"""Camera-agnostic rider pose extraction from bar-mounted, rider-facing video.

Works with any action cam (GoPro, DJI, Insta360 export, phone) — input is
just a video file. Uses MediaPipe's Tasks API (`PoseLandmarker`, VIDEO mode)
to track shoulders, elbows, hips per frame.

Requires the vision extra plus a pose-landmarker model bundle:

    pip install -e ".[vision]"   # mediapipe (Python 3.11) + opencv

Model: a `pose_landmarker*.task` bundle from MediaPipe. Resolution order:
  1. the `model_path` argument,
  2. the `SUSPENSIONLAB_POSE_MODEL` env var,
  3. `<repo>/models/pose_landmarker.task`.
See models/README.md for the download command. The 33-landmark topology is
unchanged from the old Solutions API, so KEYPOINTS indices still hold.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np

KEYPOINTS = {
    "left_shoulder": 11, "right_shoulder": 12,
    "left_elbow": 13, "right_elbow": 14,
    "left_hip": 23, "right_hip": 24,
}

_DEFAULT_MODEL = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "models",
    "pose_landmarker.task")


@dataclass
class PoseTrack:
    """Per-frame normalized keypoint positions (image coords, 0-1)."""
    timestamps_s: np.ndarray
    # dict of name -> (N, 2) arrays of (x, y); NaN where not detected
    points: dict
    fps: float
    frame_size: tuple


def _resolve_model(model_path: str | None) -> str:
    path = (model_path or os.environ.get("SUSPENSIONLAB_POSE_MODEL")
            or os.path.abspath(_DEFAULT_MODEL))
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Pose model not found at {path!r}. Download a "
            "pose_landmarker.task bundle (see models/README.md), or set "
            "SUSPENSIONLAB_POSE_MODEL / pass model_path=.")
    return path


def extract_pose(video_path: str, sample_fps: float = 10.0,
                 model_path: str | None = None,
                 min_visibility: float = 0.4) -> PoseTrack:
    """Run MediaPipe PoseLandmarker over the video at a reduced sample rate."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise FileNotFoundError(video_path)
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(int(round(src_fps / sample_fps)), 1)
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    options = vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(
            model_asset_path=_resolve_model(model_path)),
        running_mode=vision.RunningMode.VIDEO)

    ts, results = [], {k: [] for k in KEYPOINTS}
    with vision.PoseLandmarker.create_from_options(options) as landmarker:
        i = 0
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            if i % step == 0:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                # VIDEO mode needs a monotonically increasing ms timestamp.
                out = landmarker.detect_for_video(
                    mp_image, int(i / src_fps * 1000))
                ts.append(i / src_fps)
                if out.pose_landmarks:
                    lm = out.pose_landmarks[0]  # first detected person
                    for name, idx in KEYPOINTS.items():
                        p = lm[idx]
                        results[name].append(
                            (p.x, p.y) if p.visibility > min_visibility
                            else (np.nan, np.nan))
                else:
                    for name in KEYPOINTS:
                        results[name].append((np.nan, np.nan))
            i += 1
    cap.release()

    return PoseTrack(
        timestamps_s=np.asarray(ts),
        points={k: np.asarray(v) for k, v in results.items()},
        fps=src_fps / step,
        frame_size=(w, h),
    )
