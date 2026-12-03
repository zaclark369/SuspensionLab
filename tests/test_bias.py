"""Vision bias pipeline tests using a synthetic PoseTrack.

Exercises vision/bias.py (raw signal -> calibrate -> bias) without needing
MediaPipe/OpenCV: PoseTrack is a plain dataclass, so we build keypoint
arrays directly. pose.py (the MediaPipe extraction) is not covered here.
"""
import numpy as np

from suspensionlab.vision.bias import (
    BiasSeries,
    _raw_signal,
    bias_from_track,
    calibrate,
)
from suspensionlab.vision.pose import PoseTrack


def _synthetic_track(n=120, fps=10.0) -> PoseTrack:
    """Rider oscillates forward/back: shoulder width and hip-y move together
    (forward = wider shoulders in frame + hips lower). Fixed seed."""
    t = np.arange(n) / fps
    phase = np.sin(2 * np.pi * t / 6.0)            # forward-back cycle
    half_w = 0.12 + 0.03 * phase                   # apparent half shoulder width
    hip_y = 0.60 + 0.05 * phase                    # lower in frame when forward
    cx = 0.5
    ls = np.column_stack([cx - half_w, np.full(n, 0.35)])
    rs = np.column_stack([cx + half_w, np.full(n, 0.35)])
    lh = np.column_stack([np.full(n, cx - 0.08), hip_y])
    rh = np.column_stack([np.full(n, cx + 0.08), hip_y])
    return PoseTrack(timestamps_s=t,
                     points={"left_shoulder": ls, "right_shoulder": rs,
                             "left_hip": lh, "right_hip": rh},
                     fps=fps, frame_size=(1920, 1080))


def test_raw_signal_finite_and_varying():
    sig = _raw_signal(_synthetic_track())
    assert np.isfinite(sig).all()
    assert sig.std() > 0


def test_calibrate_and_bias_land_near_neutral():
    track = _synthetic_track()
    neutral = 0.42
    scale, offset = calibrate(track, neutral)
    assert scale > 0                                    # forward -> higher bias
    bias = bias_from_track(track, scale, offset)
    assert isinstance(bias, BiasSeries)
    # median raw maps back to ~neutral by construction of `offset`
    assert abs(bias.mean - neutral) < 0.05
    assert bias.std > 0
    assert bias.percentile(5) < bias.mean < bias.percentile(95)
    # calibrated range should span roughly full-back..full-forward
    assert 0.15 < bias.percentile(5) and bias.percentile(95) < 0.65


def test_nan_frames_are_tolerated():
    track = _synthetic_track()
    track.points["left_shoulder"][10:15] = np.nan       # dropped detections
    sig = _raw_signal(track)
    assert np.isnan(sig).sum() >= 1
    scale, offset = calibrate(track, 0.42)
    bias = bias_from_track(track, scale, offset)
    assert np.isfinite(bias.mean)                        # nanmean ignores gaps


def test_measured_extremes_map_exactly():
    """With forward and back weighed on scales, the clip's full-forward and
    full-back holds land on those numbers, not on the assumed 0.55 / 0.25."""
    track = _synthetic_track()
    scale, offset = calibrate(track, 0.42, forward_bias=0.61, back_bias=0.31)
    bias = bias_from_track(track, scale, offset)
    assert abs(bias.percentile(95) - 0.61) < 1e-9
    assert abs(bias.percentile(5) - 0.31) < 1e-9
