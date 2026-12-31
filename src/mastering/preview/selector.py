"""Deterministic O(N) K-weighted 30-second Preview Segment selector."""

from __future__ import annotations

import dataclasses
import math

import numpy as np
from scipy import signal


@dataclasses.dataclass(frozen=True)
class PreviewSegment:
    """Selected high-dynamic-range Preview Segment."""

    start_sec: float
    duration_sec: float
    audio: np.ndarray


def _k_weighting_sos(sample_rate: int) -> np.ndarray:
    """Approximate ITU-R BS.1770 K-weighting (60 Hz HPF + +4 dB high-shelf @ 1.68 kHz)."""
    sos_hp = signal.butter(2, 60.0, btype="highpass", fs=sample_rate, output="sos")

    gain_db = 4.0
    a_amp = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * min(1681.0, 0.45 * sample_rate) / sample_rate
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    q = 0.70710678
    alpha = sin_w0 / 2.0 * math.sqrt((a_amp + 1.0 / a_amp) * (1.0 / q - 1.0) + 2.0)
    sq = 2.0 * math.sqrt(a_amp) * alpha

    b0 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 + sq)
    b1 = -2.0 * a_amp * ((a_amp - 1.0) + (a_amp + 1.0) * cos_w0)
    b2 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 - sq)
    a0 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 + sq
    a1 = 2.0 * ((a_amp - 1.0) - (a_amp + 1.0) * cos_w0)
    a2 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 - sq
    sos_hs = np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)

    return np.vstack([sos_hp, sos_hs])


def _zscore(values: np.ndarray) -> np.ndarray:
    sd = float(np.std(values))
    if sd <= 1e-9:
        return np.zeros_like(values)
    return (values - float(np.mean(values))) / sd


def select_preview_segment(
    audio: np.ndarray,
    sample_rate: int,
    duration_sec: float = 30.0,
    start_sec: float | None = None,
) -> PreviewSegment:
    """Select a 30-second high-dynamic-range Preview Segment (or slice at start_sec).

    - If the track is shorter than or equal to ``duration_sec``, returns the full track.
    - If ``start_sec`` is provided, clamps it to valid bounds and slices cleanly.
    - Otherwise scores 30 s windows at 0.5 s hops using K-weighted 3 s short-term
      loudness (0.6 z-score weight) + local dynamic range P95-P10 (0.4 z-score weight)
      with -60 LUFS silence gating and earliest-timestamp tie-breaking.
    """
    n_samples = len(audio)
    win_samples = int(round(duration_sec * sample_rate))
    if n_samples <= win_samples:
        return PreviewSegment(
            start_sec=0.0,
            duration_sec=n_samples / float(sample_rate),
            audio=audio.copy(),
        )

    if start_sec is not None:
        max_start = (n_samples - win_samples) / float(sample_rate)
        clamped_start = float(np.clip(start_sec, 0.0, max_start))
        s0 = int(round(clamped_start * sample_rate))
        return PreviewSegment(
            start_sec=s0 / float(sample_rate),
            duration_sec=win_samples / float(sample_rate),
            audio=audio[s0 : s0 + win_samples].copy(),
        )

    k_weighted = signal.sosfilt(_k_weighting_sos(sample_rate), audio, axis=0)

    # 10 Hz frame power (100 ms hop): sum stereo channel mean-square powers per ITU-R BS.1770
    hop = max(1, sample_rate // 10)
    n_frames = n_samples // hop
    win_frames = int(round(duration_sec * 10.0))
    if n_frames < win_frames:
        return PreviewSegment(
            start_sec=0.0,
            duration_sec=win_samples / float(sample_rate),
            audio=audio[:win_samples].copy(),
        )

    frames = k_weighted[: n_frames * hop].reshape(n_frames, hop, audio.shape[1])
    frame_power = np.sum(np.mean(frames ** 2, axis=1), axis=1)

    # 3-second short-term loudness (30 frames at 10 Hz)
    st_len = 30
    kernel = np.ones(st_len, dtype=np.float64) / st_len
    st_power = np.convolve(frame_power, kernel, mode="same")
    st_lufs = -0.691 + 10.0 * np.log10(np.maximum(st_power, 1e-12))

    step = 5  # 0.5 s hop
    starts = list(range(0, n_frames - win_frames + 1, step))
    means = np.empty(len(starts), dtype=np.float64)
    local_dr = np.empty(len(starts), dtype=np.float64)
    min_active_frames = max(10, win_frames // 2)

    for idx, s in enumerate(starts):
        seg = st_lufs[s : s + win_frames]
        active = seg[seg > -60.0]
        if len(active) < min_active_frames:
            means[idx] = -70.0
            local_dr[idx] = 0.0
        else:
            means[idx] = float(np.mean(active))
            local_dr[idx] = float(np.percentile(active, 95) - np.percentile(active, 10))

    scores = 0.6 * _zscore(means) + 0.4 * _zscore(local_dr)
    best_idx = int(np.argmax(scores))
    chosen_start_sec = starts[best_idx] * 0.1
    start_sample = int(round(chosen_start_sec * sample_rate))
    return PreviewSegment(
        start_sec=chosen_start_sec,
        duration_sec=win_samples / float(sample_rate),
        audio=audio[start_sample : start_sample + win_samples].copy(),
    )
