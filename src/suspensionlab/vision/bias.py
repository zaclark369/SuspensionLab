"""Turn pose keypoints into a fore-aft weight-bias time series.

Principle: with a bar-mounted camera facing the rider, the rider moving
FORWARD makes them larger in frame (shoulder width grows, hips drop lower
in frame and closer); moving BACK does the opposite. We build a bias
signal from:
  1. apparent shoulder width (proxy for chest-to-bar distance)
  2. hip vertical position in frame
then calibrate against a short "calibration wiggle" clip where the rider
deliberately moves full-forward and full-back on a stand, which establishes
the endpoints of that rider's range so the raw signal can be mapped onto a
bias fraction.

Note this observes the RIDER only — body position relative to the bars. It
never measures the suspension's state (see the predictive-only rule in
the README).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .pose import PoseTrack


@dataclass
class BiasSeries:
    timestamps_s: np.ndarray
    bias: np.ndarray  # rider CoG as fraction of wheelbase from rear axle

    @property
    def mean(self) -> float:
        return float(np.nanmean(self.bias))

    @property
    def std(self) -> float:
        return float(np.nanstd(self.bias))

    def percentile(self, p: float) -> float:
        return float(np.nanpercentile(self.bias, p))


def _raw_signal(track: PoseTrack) -> np.ndarray:
    """Uncalibrated fore-aft proxy in arbitrary units (higher = forward)."""
    ls = track.points["left_shoulder"]
    rs = track.points["right_shoulder"]
    lh = track.points["left_hip"]
    rh = track.points["right_hip"]

    shoulder_w = np.hypot(ls[:, 0] - rs[:, 0], ls[:, 1] - rs[:, 1])
    hip_y = (lh[:, 1] + rh[:, 1]) / 2.0  # larger y = lower in frame = closer/fwd

    # z-score each component, combine
    def z(a):
        return (a - np.nanmean(a)) / (np.nanstd(a) + 1e-9)

    sig = 0.6 * z(shoulder_w) + 0.4 * z(hip_y)

    # light smoothing (moving average over ~0.3 s)
    n = max(int(0.3 * track.fps), 1)
    kernel = np.ones(n) / n
    valid = ~np.isnan(sig)
    sig_f = np.where(valid, sig, 0.0)
    smoothed = np.convolve(sig_f, kernel, mode="same")
    norm = np.convolve(valid.astype(float), kernel, mode="same")
    return np.where(norm > 0, smoothed / np.clip(norm, 1e-9, None), np.nan)


# Used only when the rider hasn't weighed their extremes on two scales.
ASSUMED_FORWARD_BIAS = 0.55
ASSUMED_BACK_BIAS = 0.25


def calibrate(track: PoseTrack, neutral_bias: float,
              forward_bias: float | None = None,
              back_bias: float | None = None) -> tuple:
    """From a calibration clip (full-forward and full-back holds), return
    (scale, offset) mapping the raw signal to bias fraction.

    With both extremes measured on scales, the clip's full-forward and
    full-back holds map straight onto them. Without, the extremes are assumed
    and the clip's median is pinned to the rider's neutral bias.
    """
    raw = _raw_signal(track)
    hi = np.nanpercentile(raw, 95)   # full forward
    lo = np.nanpercentile(raw, 5)    # full back
    span = max(hi - lo, 1e-9)
    if forward_bias is not None and back_bias is not None:
        scale = (forward_bias - back_bias) / span
        return scale, back_bias - scale * lo
    scale = (ASSUMED_FORWARD_BIAS - ASSUMED_BACK_BIAS) / span
    return scale, neutral_bias - scale * np.nanmedian(raw)


def bias_from_track(track: PoseTrack, scale: float, offset: float) -> BiasSeries:
    raw = _raw_signal(track)
    return BiasSeries(track.timestamps_s, raw * scale + offset)
