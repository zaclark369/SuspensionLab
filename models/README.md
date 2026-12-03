# Pose model bundle

`vision/pose.py` needs a MediaPipe **PoseLandmarker** `.task` bundle. The
binary is **not committed** (gitignored) — download it once:

```bash
# lite (~5.5 MB) — enough for setup-level fore-aft tracking
curl -L -o models/pose_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task
```

Variants (swap the URL): `pose_landmarker_full` (~9 MB, more accurate),
`pose_landmarker_heavy` (~29 MB). Source: Google's official MediaPipe model
bucket.

Resolution order in `extract_pose`: `model_path` arg →
`SUSPENSIONLAB_POSE_MODEL` env var → `models/pose_landmarker.task`.

Requires the Python 3.11 venv (`.venv311`) — MediaPipe doesn't install on
3.14.
