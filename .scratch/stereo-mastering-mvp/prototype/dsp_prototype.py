# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = [
#   "numpy>=1.26",
#   "scipy>=1.13",
#   "soundfile>=0.12",
#   "pyloudnorm>=0.1.1",
#   "soxr>=0.5",
# ]
# ///
"""
PROTOTYPE — Throwaway DSP verification script for ticket 07.
Not production code. Validates ADR-0001 + tickets 02/04/06:
  - O(N) K-weighted 30s Preview Segment selector
  - Two-phase analyze() -> MasteringPlan -> render() seam
  - 6-band parametric IIR EQ fitting (Bristow-Johnson biquads + least_squares + sosfilt)
  - Giannoulis log-domain feed-forward bus compressor (stereo-linked, soft knee)
  - Orthonormal M/S stereo width matching with r >= 0.2 guardrail & 110 Hz Side HPF
  - Parameter-delta intensity scaling (0% -> 100%)
  - Pipeline-owned 4x oversampled true-peak lookahead limiter + closed-loop LUFS
  - Mandatory re-read QA Gate on 24-bit WAV output
"""

from __future__ import annotations

import argparse
import dataclasses
import math
import time
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
import soxr
from scipy import optimize, signal


# ---------------------------------------------------------------------------
# 1. Domain Structures (matching LEXICON.md & ADR-0001)
# ---------------------------------------------------------------------------

THIRD_OCTAVE_FREQS = np.array(
    [
        31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630,
        800, 1000, 1250, 1600, 2000, 2500, 3150, 4000, 5000, 6300, 8000,
        10000, 12500, 16000,
    ],
    dtype=np.float64,
)

EQ_BAND_DEFAULTS = [
    ("low_shelf", 90.0, 0.707),
    ("peak", 250.0, 1.0),
    ("peak", 900.0, 1.0),
    ("peak", 2800.0, 1.1),
    ("peak", 6500.0, 1.1),
    ("high_shelf", 12000.0, 0.707),
]


@dataclasses.dataclass
class ReferenceProfile:
    name: str
    # Target relative spectral shape in dB (zero-mean across THIRD_OCTAVE_FREQS)
    spectral_shape_db: np.ndarray
    target_crest_db: float
    target_side_ratio_db: float  # 20*log10(rms(S)/rms(M))


@dataclasses.dataclass
class EQBand:
    kind: str
    freq_hz: float
    q: float
    gain_db: float


@dataclasses.dataclass
class MasteringPlan:
    profile_name: str
    eq_bands: List[EQBand]
    comp_threshold_db: float
    comp_ratio: float
    comp_attack_ms: float
    comp_release_ms: float
    comp_knee_db: float
    side_gain_delta_db: float
    input_lufs: float
    input_crest_db: float
    input_side_ratio_db: float
    input_correlation: float


def make_builtin_profiles() -> Dict[str, ReferenceProfile]:
    """4 parametric Reference Profile descriptors (ticket 04)."""
    log_f = np.log2(THIRD_OCTAVE_FREQS / 1000.0)
    # Pink-like baseline tilt (~ -3 dB/oct relative to flat, expressed as zero-mean)
    balanced = -1.2 * log_f
    balanced -= np.mean(balanced)

    warm = balanced + np.where(THIRD_OCTAVE_FREQS < 350, 1.5, 0.0) - np.where(THIRD_OCTAVE_FREQS > 6000, 1.4, 0.0)
    warm -= np.mean(warm)

    punchy = balanced + np.where((THIRD_OCTAVE_FREQS >= 50) & (THIRD_OCTAVE_FREQS <= 125), 2.0, 0.0)
    punchy += np.where((THIRD_OCTAVE_FREQS >= 2500) & (THIRD_OCTAVE_FREQS <= 5000), 1.4, 0.0)
    punchy -= np.where((THIRD_OCTAVE_FREQS >= 250) & (THIRD_OCTAVE_FREQS <= 500), 1.0, 0.0)
    punchy -= np.mean(punchy)

    bright = balanced + np.where(THIRD_OCTAVE_FREQS >= 5000, 2.2, 0.0) - np.where(THIRD_OCTAVE_FREQS < 120, 0.6, 0.0)
    bright -= np.mean(bright)

    return {
        "Balanced": ReferenceProfile("Balanced", balanced, target_crest_db=11.5, target_side_ratio_db=-7.5),
        "Warm": ReferenceProfile("Warm", warm, target_crest_db=12.0, target_side_ratio_db=-8.0),
        "Punchy": ReferenceProfile("Punchy", punchy, target_crest_db=9.5, target_side_ratio_db=-6.5),
        "Bright": ReferenceProfile("Bright", bright, target_crest_db=12.5, target_side_ratio_db=-6.0),
    }


# ---------------------------------------------------------------------------
# 2. Biquad Design (Bristow-Johnson Audio EQ Cookbook)
# ---------------------------------------------------------------------------

def biquad_sos(kind: str, freq_hz: float, q: float, gain_db: float, sr: int) -> np.ndarray:
    """Return a single 1x6 SOS row for peaking, low_shelf, or high_shelf."""
    if abs(gain_db) < 1e-12:
        return np.array([[1.0, 0.0, 0.0, 1.0, 0.0, 0.0]], dtype=np.float64)

    a_amp = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * min(freq_hz, 0.45 * sr) / sr
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)

    if kind == "peak":
        alpha = sin_w0 / (2.0 * q)
        b0 = 1.0 + alpha * a_amp
        b1 = -2.0 * cos_w0
        b2 = 1.0 - alpha * a_amp
        a0 = 1.0 + alpha / a_amp
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha / a_amp
    elif kind == "low_shelf":
        alpha = sin_w0 / 2.0 * math.sqrt((a_amp + 1.0 / a_amp) * (1.0 / q - 1.0) + 2.0)
        sq = 2.0 * math.sqrt(a_amp) * alpha
        b0 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cos_w0 + sq)
        b1 = 2.0 * a_amp * ((a_amp - 1.0) - (a_amp + 1.0) * cos_w0)
        b2 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cos_w0 - sq)
        a0 = (a_amp + 1.0) + (a_amp - 1.0) * cos_w0 + sq
        a1 = -2.0 * ((a_amp - 1.0) + (a_amp + 1.0) * cos_w0)
        a2 = (a_amp + 1.0) + (a_amp - 1.0) * cos_w0 - sq
    elif kind == "high_shelf":
        alpha = sin_w0 / 2.0 * math.sqrt((a_amp + 1.0 / a_amp) * (1.0 / q - 1.0) + 2.0)
        sq = 2.0 * math.sqrt(a_amp) * alpha
        b0 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 + sq)
        b1 = -2.0 * a_amp * ((a_amp - 1.0) + (a_amp + 1.0) * cos_w0)
        b2 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 - sq)
        a0 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 + sq
        a1 = 2.0 * ((a_amp - 1.0) - (a_amp + 1.0) * cos_w0)
        a2 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 - sq
    else:
        raise ValueError(f"Unknown biquad kind: {kind}")

    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def eq_chain_response_db(bands: List[EQBand], freqs_hz: np.ndarray, sr: int) -> np.ndarray:
    sos = np.vstack([biquad_sos(b.kind, b.freq_hz, b.q, b.gain_db, sr) for b in bands])
    _, h = signal.sosfreqz(sos, worN=freqs_hz, fs=sr)
    return 20.0 * np.log10(np.maximum(np.abs(h), 1e-12))


# ---------------------------------------------------------------------------
# 3. Acoustic Descriptors & O(N) K-Weighted 30s Preview Segment Selector
# ---------------------------------------------------------------------------

def measure_true_peak_dbtp(audio: np.ndarray, sr: int, quality: str = "MQ") -> float:
    """4x oversampled true-peak measurement (ITU-R BS.1770-4 Annex 2)."""
    upsampled = soxr.resample(audio, sr, sr * 4, quality=quality)
    peak = float(np.max(np.abs(upsampled)))
    return 20.0 * math.log10(max(peak, 1e-12))


def measure_descriptors(audio: np.ndarray, sr: int) -> Tuple[np.ndarray, float, float, float, float]:
    """Return (third_oct_db_zero_mean, lufs, crest_db, side_ratio_db, correlation)."""
    mono = 0.5 * (audio[:, 0] + audio[:, 1])
    freqs, psd = signal.welch(mono, fs=sr, nperseg=min(8192, len(mono)), window="hann")
    # Integrate PSD in 1/3-octave bands
    band_db = np.zeros_like(THIRD_OCTAVE_FREQS)
    half_bw = 2.0 ** (1.0 / 6.0)
    for i, fc in enumerate(THIRD_OCTAVE_FREQS):
        mask = (freqs >= fc / half_bw) & (freqs <= fc * half_bw)
        power = float(np.mean(psd[mask])) if np.any(mask) else 1e-12
        band_db[i] = 10.0 * math.log10(max(power, 1e-12))
    band_db -= np.mean(band_db)

    meter = pyln.Meter(sr)
    lufs = float(meter.integrated_loudness(audio))

    rms = float(np.sqrt(np.mean(audio ** 2)))
    peak = float(np.max(np.abs(audio)))
    crest_db = 20.0 * math.log10(max(peak, 1e-12) / max(rms, 1e-12))

    mid = (audio[:, 0] + audio[:, 1]) / math.sqrt(2.0)
    side = (audio[:, 0] - audio[:, 1]) / math.sqrt(2.0)
    rms_m = float(np.sqrt(np.mean(mid ** 2)))
    rms_s = float(np.sqrt(np.mean(side ** 2)))
    side_ratio_db = 20.0 * math.log10(max(rms_s, 1e-12) / max(rms_m, 1e-12))

    denom = float(np.sqrt(np.sum(audio[:, 0] ** 2) * np.sum(audio[:, 1] ** 2)))
    corr = float(np.sum(audio[:, 0] * audio[:, 1]) / max(denom, 1e-12))
    return band_db, lufs, crest_db, side_ratio_db, corr


def select_preview_segment(audio: np.ndarray, sr: int, preview_sec: float = 30.0) -> Tuple[float, np.ndarray]:
    """Deterministic O(N) K-weighted sliding-window 30s Preview Segment selector."""
    n = len(audio)
    win_samples = int(preview_sec * sr)
    if n <= win_samples:
        return 0.0, audio.copy()

    # Approximate K-weighting using high-pass (60 Hz) + high-shelf (+4 dB @ 1.6 kHz)
    sos_hp = signal.butter(2, 60.0, btype="highpass", fs=sr, output="sos")
    sos_hs = biquad_sos("high_shelf", 1681.0, 0.707, 4.0, sr)
    kw = signal.sosfilt(np.vstack([sos_hp, sos_hs]), audio, axis=0)

    # Downsample power envelope to 10 Hz frames (100 ms hop)
    hop = max(1, sr // 10)
    n_frames = n // hop
    frames = kw[: n_frames * hop].reshape(n_frames, hop, 2)
    frame_pow = np.mean(frames ** 2, axis=(1, 2))

    # 3-second short-term loudness (30 frames at 10 Hz)
    st_len = 30
    kernel = np.ones(st_len) / st_len
    st_pow = np.convolve(frame_pow, kernel, mode="same")
    st_lufs = -0.691 + 10.0 * np.log10(np.maximum(st_pow, 1e-12))

    # Evaluate 30s windows every 0.5s (5 frames)
    win_frames = int(preview_sec * 10)
    step = 5
    starts = list(range(0, n_frames - win_frames + 1, step))
    means = np.empty(len(starts))
    lras = np.empty(len(starts))
    for idx, s in enumerate(starts):
        seg = st_lufs[s : s + win_frames]
        active = seg[seg > -60.0]
        if len(active) < 10:
            means[idx] = -70.0
            lras[idx] = 0.0
        else:
            means[idx] = float(np.mean(active))
            lras[idx] = float(np.percentile(active, 95) - np.percentile(active, 10))

    def zscore(x: np.ndarray) -> np.ndarray:
        sd = float(np.std(x))
        return (x - float(np.mean(x))) / sd if sd > 1e-9 else np.zeros_like(x)

    scores = 0.6 * zscore(means) + 0.4 * zscore(lras)
    best_idx = int(np.argmax(scores))
    start_sec = starts[best_idx] * 0.1
    s0 = int(start_sec * sr)
    return start_sec, audio[s0 : s0 + win_samples].copy()


# ---------------------------------------------------------------------------
# 4. Phase 1: analyze() -> MasteringPlan
# ---------------------------------------------------------------------------

def analyze(audio: np.ndarray, sr: int, profile: ReferenceProfile) -> MasteringPlan:
    band_db, lufs, crest_db, side_ratio_db, corr = measure_descriptors(audio, sr)
    target_delta_db = np.clip(profile.spectral_shape_db - band_db, -6.0, 6.0)

    def residuals(gains: np.ndarray) -> np.ndarray:
        bands = [
            EQBand(kind, f, q, float(g))
            for (kind, f, q), g in zip(EQ_BAND_DEFAULTS, gains)
        ]
        resp = eq_chain_response_db(bands, THIRD_OCTAVE_FREQS, sr)
        resp -= np.mean(resp)
        # Small L2 regularization keeps EQ gentle and musical
        return np.concatenate([resp - target_delta_db, 0.15 * gains])

    res = optimize.least_squares(
        residuals,
        x0=np.zeros(len(EQ_BAND_DEFAULTS)),
        bounds=(-6.0, 6.0),
        max_nfev=80,
    )
    eq_bands = [
        EQBand(kind, f, q, float(g))
        for (kind, f, q), g in zip(EQ_BAND_DEFAULTS, res.x)
    ]

    # Dynamics: conservative bus glue driven by positive crest-factor delta
    crest_delta = max(0.0, crest_db - profile.target_crest_db)
    comp_ratio = float(np.clip(1.0 + 0.22 * crest_delta, 1.1, 2.5))
    rms_db = 20.0 * math.log10(max(float(np.sqrt(np.mean(audio ** 2))), 1e-12))
    comp_thresh_db = float(rms_db - 2.0)

    # Stereo M/S Side-gain delta clamped to +-3 dB
    side_delta_db = float(np.clip(profile.target_side_ratio_db - side_ratio_db, -3.0, 3.0))

    return MasteringPlan(
        profile_name=profile.name,
        eq_bands=eq_bands,
        comp_threshold_db=comp_thresh_db,
        comp_ratio=comp_ratio,
        comp_attack_ms=15.0,
        comp_release_ms=120.0,
        comp_knee_db=4.0,
        side_gain_delta_db=side_delta_db,
        input_lufs=lufs,
        input_crest_db=crest_db,
        input_side_ratio_db=side_ratio_db,
        input_correlation=corr,
    )


# ---------------------------------------------------------------------------
# 5. Phase 2: render() — Parameter-Delta Scaling + DSP + True-Peak Limiter
# ---------------------------------------------------------------------------

def apply_bus_compressor(
    audio: np.ndarray,
    sr: int,
    threshold_db: float,
    ratio: float,
    attack_ms: float,
    release_ms: float,
    knee_db: float,
) -> np.ndarray:
    """Giannoulis et al. (JAES 2012) log-domain feed-forward bus compressor (vectorized block envelope)."""
    if ratio <= 1.01:
        return audio

    # Stereo-linked sidechain level in dB
    sc = np.maximum(np.abs(audio[:, 0]), np.abs(audio[:, 1]))
    sc_db = 20.0 * np.log10(np.maximum(sc, 1e-12))

    # Static soft-knee gain computer (Gain Reduction <= 0 dB)
    over = sc_db - threshold_db
    half_k = 0.5 * knee_db
    gr_inst = np.zeros_like(sc_db)
    in_knee = (over > -half_k) & (over < half_k)
    above = over >= half_k
    slope = (1.0 / ratio) - 1.0
    gr_inst[in_knee] = slope * ((over[in_knee] + half_k) ** 2) / (2.0 * knee_db)
    gr_inst[above] = slope * over[above]

    # Smooth gain reduction at 1 ms control rate for fast pure-NumPy/SciPy execution
    ctrl_hop = max(1, int(sr * 0.001))
    n_blocks = int(math.ceil(len(audio) / ctrl_hop))
    pad = n_blocks * ctrl_hop - len(audio)
    gr_padded = np.pad(gr_inst, (0, pad), mode="edge").reshape(n_blocks, ctrl_hop)
    gr_ctrl = np.min(gr_padded, axis=1)  # most negative (peak GR) per 1 ms

    a_att = math.exp(-1.0 / max(attack_ms, 0.5))
    a_rel = math.exp(-1.0 / max(release_ms, 5.0))
    env = np.empty_like(gr_ctrl)
    y = 0.0
    for i, x in enumerate(gr_ctrl):
        if x < y:
            y = a_att * y + (1.0 - a_att) * x
        else:
            y = a_rel * y + (1.0 - a_rel) * x
        env[i] = y

    # Upsample control envelope smoothly back to sample rate
    gr_smooth = np.repeat(env, ctrl_hop)[: len(audio)]
    gain_lin = 10.0 ** (gr_smooth / 20.0)
    return audio * gain_lin[:, None]


def apply_stereo_width(audio: np.ndarray, sr: int, side_gain_delta_db: float) -> np.ndarray:
    """Orthonormal M/S stereo enhancement with 110 Hz Side HPF & r >= +0.2 correlation guardrail."""
    if abs(side_gain_delta_db) < 1e-3:
        return audio

    inv_s2 = 1.0 / math.sqrt(2.0)
    mid = (audio[:, 0] + audio[:, 1]) * inv_s2
    side = (audio[:, 0] - audio[:, 1]) * inv_s2

    # Keep sub-bass (<110 Hz) mono-stable on Side channel
    sos_hp = signal.butter(2, 110.0, btype="highpass", fs=sr, output="sos")
    side_hi = signal.sosfilt(sos_hp, side)
    side_lo = side - side_hi

    # Enforce r >= +0.2 mono correlation guardrail
    gain_lin = 10.0 ** (side_gain_delta_db / 20.0)
    e_m = float(np.sum(mid ** 2))
    e_s = float(np.sum((side_lo + side_hi * gain_lin) ** 2))
    # Correlation r = (E_M - E_S) / (E_M + E_S) >= 0.2  =>  E_S <= (2/3) E_M
    if e_s > (2.0 / 3.0) * e_m and gain_lin > 1.0:
        max_es = (2.0 / 3.0) * e_m
        scale = math.sqrt(max(max_es, 1e-12) / max(e_s, 1e-12))
        gain_lin = max(1.0, gain_lin * scale)

    side_out = side_lo + side_hi * gain_lin
    left = (mid + side_out) * inv_s2
    right = (mid - side_out) * inv_s2
    return np.column_stack([left, right])


def apply_true_peak_limiter(
    audio: np.ndarray,
    sr: int,
    ceiling_dbtp: float,
    lookahead_ms: float = 3.0,
    release_ms: float = 60.0,
) -> np.ndarray:
    """4x oversampled true-peak lookahead brickwall limiter (pure NumPy/SciPy/soxr)."""
    ceiling_lin = 10.0 ** (ceiling_dbtp / 20.0)
    # Fast path: if sample peak is >3 dB below ceiling, true peak cannot exceed ceiling
    if float(np.max(np.abs(audio))) < ceiling_lin * 0.7:
        return audio

    upsampled = soxr.resample(audio, sr, sr * 4, quality="MQ")
    if float(np.max(np.abs(upsampled))) <= ceiling_lin:
        return audio
    # Max true peak per original sample across 4x sub-samples and both channels
    n_orig = len(audio)
    up_trim = upsampled[: n_orig * 4]
    if len(up_trim) < n_orig * 4:
        up_trim = np.pad(up_trim, ((0, n_orig * 4 - len(up_trim)), (0, 0)))
    tp_env = np.max(np.abs(up_trim.reshape(n_orig, 4, 2)), axis=(1, 2))

    # Lookahead peak-hold via sliding maximum filter
    la_samples = max(1, int(sr * lookahead_ms / 1000.0))
    from scipy.ndimage import maximum_filter1d
    held_peak = maximum_filter1d(tp_env, size=la_samples, mode="nearest")

    # Required gain per sample
    req_gain = np.minimum(1.0, ceiling_lin / np.maximum(held_peak, 1e-12))

    # Smooth release at 0.5 ms control hops, instant attack
    ctrl_hop = max(1, int(sr * 0.0005))
    n_blocks = int(math.ceil(n_orig / ctrl_hop))
    pad = n_blocks * ctrl_hop - n_orig
    g_ctrl = np.min(np.pad(req_gain, (0, pad), mode="edge").reshape(n_blocks, ctrl_hop), axis=1)

    a_rel = math.exp(-0.5 / max(release_ms, 5.0))
    env = np.empty_like(g_ctrl)
    y = 1.0
    for i, g in enumerate(g_ctrl):
        if g < y:
            y = g  # instant attack
        else:
            y = a_rel * y + (1.0 - a_rel) * g
        env[i] = y

    gain_smooth = np.minimum(req_gain, np.repeat(env, ctrl_hop)[:n_orig])
    # Smooth tiny zipper steps with short Hann window (~0.5 ms)
    k_len = max(3, int(sr * 0.0005) | 1)
    win = np.hanning(k_len)
    win /= np.sum(win)
    gain_smooth = np.minimum(req_gain, np.convolve(gain_smooth, win, mode="same"))

    out = audio * gain_smooth[:, None]
    # Final safety trim if 4x inter-sample peak crept above ceiling by >0.02 dB
    final_tp = measure_true_peak_dbtp(out, sr)
    if final_tp > ceiling_dbtp:
        out = out * (10.0 ** ((ceiling_dbtp - final_tp - 0.02) / 20.0))
    return out


def render(
    audio: np.ndarray,
    sr: int,
    plan: MasteringPlan,
    intensity: float = 0.7,
    stereo_enhance: bool = False,
    target_lufs: float = -14.0,
    target_dbtp: float = -1.0,
) -> np.ndarray:
    """Apply MasteringPlan with parameter-delta scaling + pipeline-owned closed-loop loudness/limiter."""
    alpha = float(np.clip(intensity, 0.0, 1.0))
    x = audio.astype(np.float64, copy=True)

    # 1. Parameter-delta scaled 6-band parametric IIR EQ
    if alpha > 0.0:
        sos = np.vstack([
            biquad_sos(b.kind, b.freq_hz, b.q, alpha * b.gain_db, sr)
            for b in plan.eq_bands
        ])
        x = signal.sosfilt(sos, x, axis=0)

        # 2. Parameter-delta scaled bus compressor
        scaled_ratio = 1.0 + alpha * (plan.comp_ratio - 1.0)
        x = apply_bus_compressor(
            x, sr,
            threshold_db=plan.comp_threshold_db,
            ratio=scaled_ratio,
            attack_ms=plan.comp_attack_ms,
            release_ms=plan.comp_release_ms,
            knee_db=plan.comp_knee_db,
        )

        # 3. Optional stereo-image enhancement
        if stereo_enhance:
            x = apply_stereo_width(x, sr, alpha * plan.side_gain_delta_db)

    # 4. Pipeline-owned closed-loop LUFS + 4x oversampled true-peak limiter (3 iterations)
    meter = pyln.Meter(sr)
    y = x
    for _ in range(3):
        cur_lufs = float(meter.integrated_loudness(y))
        if math.isinf(cur_lufs) or math.isnan(cur_lufs):
            break
        err_lu = target_lufs - cur_lufs
        if abs(err_lu) < 0.08 and measure_true_peak_dbtp(y, sr) <= target_dbtp + 0.02:
            break
        y = y * (10.0 ** (err_lu / 20.0))
        y = apply_true_peak_limiter(y, sr, ceiling_dbtp=target_dbtp)
    return y


# ---------------------------------------------------------------------------
# 6. QA Gate (re-reads rendered 24-bit WAV from disk)
# ---------------------------------------------------------------------------

def qa_gate(
    out_path: Path,
    expected_samples: int,
    expected_sr: int,
    target_lufs: float,
    target_dbtp: float,
) -> Tuple[bool, Dict[str, object]]:
    if not out_path.exists() or out_path.stat().st_size == 0:
        return False, {"error": "empty_or_missing"}
    data, sr = sf.read(out_path, dtype="float64", always_2d=True)
    lufs = float(pyln.Meter(sr).integrated_loudness(data))
    dbtp = measure_true_peak_dbtp(data, sr)
    has_nan_inf = bool(not np.all(np.isfinite(data)))
    ok = (
        sr == expected_sr
        and data.shape == (expected_samples, 2)
        and not has_nan_inf
        and dbtp <= target_dbtp + 0.05
        and dbtp <= 0.0
        and abs(lufs - target_lufs) <= 0.5
    )
    return ok, {
        "bytes": out_path.stat().st_size,
        "sr": sr,
        "samples": data.shape[0],
        "lufs": round(lufs, 2),
        "dbtp": round(dbtp, 2),
        "nan_inf": has_nan_inf,
        "passed": ok,
    }


# ---------------------------------------------------------------------------
# 7. Synthetic Realistic Stereo Test Tracks
# ---------------------------------------------------------------------------

def synth_test_tracks(sr: int = 48000, duration_sec: float = 45.0) -> Dict[str, np.ndarray]:
    """Generate 3 distinct stereo test mixes with realistic tonal/dynamic/stereo flaws."""
    rng = np.random.default_rng(42)
    n = int(sr * duration_sec)
    t = np.arange(n, dtype=np.float64) / sr

    # Envelope: quiet verse (0-12s), big dynamic chorus (12-38s), quiet outro (38-45s)
    env = np.where((t >= 12.0) & (t <= 38.0), 1.0, 0.25)
    env = signal.sosfilt(signal.butter(1, 0.8, fs=sr, output="sos"), env)

    # 1. Muddy/Quiet Acoustic-style mix (excess 250 Hz, dull >6 kHz, high crest, narrow)
    base_noise = rng.standard_normal((n, 2))
    sos_mud = signal.butter(2, [120, 450], btype="bandpass", fs=sr, output="sos")
    sos_body = signal.butter(2, 1800, btype="lowpass", fs=sr, output="sos")
    chords = (
        0.3 * np.sin(2 * math.pi * 110 * t)
        + 0.25 * np.sin(2 * math.pi * 220 * t)
        + 0.2 * np.sin(2 * math.pi * 330 * t)
        + 0.12 * np.sin(2 * math.pi * 660 * t)
    )
    plucks = np.exp(-((t % 0.5) * 14.0)) * np.sin(2 * math.pi * 440 * t)
    muddy_l = (0.35 * chords + 0.5 * plucks + 0.15 * signal.sosfilt(sos_mud, base_noise[:, 0]) + 0.05 * signal.sosfilt(sos_body, base_noise[:, 0])) * env
    muddy_r = (0.35 * chords + 0.45 * plucks + 0.15 * signal.sosfilt(sos_mud, base_noise[:, 1]) + 0.05 * signal.sosfilt(sos_body, base_noise[:, 1])) * env
    muddy = np.column_stack([muddy_l, muddy_r]) * 0.18

    # 2. Bright/Thin Pop-style mix (thin sub, harsh 3-6 kHz, wider stereo)
    sos_harsh = signal.butter(2, [2800, 7500], btype="bandpass", fs=sr, output="sos")
    pad_l = 0.25 * np.sin(2 * math.pi * 261.6 * t) + 0.2 * np.sin(2 * math.pi * 523.2 * t)
    pad_r = 0.25 * np.sin(2 * math.pi * 329.6 * t) + 0.2 * np.sin(2 * math.pi * 659.2 * t)
    hat = np.exp(-((t % 0.25) * 35.0)) * signal.sosfilt(sos_harsh, rng.standard_normal(n))
    thin = np.column_stack([pad_l + 0.8 * hat, pad_r + 0.7 * hat]) * env[:, None] * 0.28

    # 3. Dynamic Electronic/Punchy mix (deep 55 Hz kick + sharp transient snare + wide synth)
    kick = np.exp(-((t % 0.5) * 10.0)) * np.sin(2 * math.pi * (55 + 90 * np.exp(-((t % 0.5) * 28.0))) * t)
    snare = np.exp(-(((t + 0.25) % 0.5) * 22.0)) * rng.standard_normal(n) * 0.6
    synth_l = 0.18 * signal.sawtooth(2 * math.pi * 130.8 * t)
    synth_r = 0.18 * signal.sawtooth(2 * math.pi * 131.5 * t)
    edm = np.column_stack([kick + snare + synth_l, kick + snare + synth_r]) * env[:, None] * 0.35

    return {
        "01_muddy_quiet_acoustic": muddy,
        "02_bright_thin_pop": thin,
        "03_dynamic_electronic": edm,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ticket 07 DSP Prototype")
    parser.add_argument("--input", type=Path, default=None, help="Optional real stereo audio file")
    args = parser.parse_args()

    out_dir = Path(__file__).parent / "out"
    out_dir.mkdir(parents=True, exist_ok=True)
    profiles = make_builtin_profiles()
    sr = 48000

    print("=== Ticket 07 Throwaway DSP Prototype ===")
    if args.input:
        data, sr = sf.read(args.input, dtype="float64", always_2d=True)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        tracks = {args.input.stem: data}
    else:
        tracks = synth_test_tracks(sr=sr, duration_sec=45.0)

    test_matrix = [
        ("01_muddy_quiet_acoustic", "Balanced", -14.0, -1.0, False),
        ("02_bright_thin_pop", "Warm", -16.0, -1.0, True),
        ("03_dynamic_electronic", "Punchy", -14.0, -1.0, True),
    ]

    for name, audio in tracks.items():
        match = [m for m in test_matrix if m[0] == name]
        prof_name, tgt_lufs, tgt_dbtp, st_enh = match[0][1:] if match else ("Balanced", -14.0, -1.0, False)
        prof = profiles[prof_name]

        t0 = time.perf_counter()
        start_sec, preview = select_preview_segment(audio, sr, 30.0)
        t_sel = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        plan = analyze(audio, sr, prof)
        t_ana = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        prev_out = render(preview, sr, plan, intensity=0.7, stereo_enhance=st_enh, target_lufs=tgt_lufs, target_dbtp=tgt_dbtp)
        t_prev = (time.perf_counter() - t2) * 1000.0

        out_path = out_dir / f"{name}_{prof_name.lower()}_preview.wav"
        sf.write(out_path, prev_out, sr, subtype="PCM_24")
        qa_ok, qa_info = qa_gate(out_path, len(preview), sr, tgt_lufs, tgt_dbtp)

        _, out_lufs, out_crest, out_side, out_corr = measure_descriptors(prev_out, sr)
        eq_str = ", ".join(f"{b.freq_hz:.0f}Hz:{b.gain_db:+.1f}dB" for b in plan.eq_bands)
        print(f"\n[{name}] -> Profile={prof_name}, Target={tgt_lufs} LUFS / {tgt_dbtp} dBTP, StereoEnh={st_enh}")
        print(f"  Preview selected: start={start_sec:.1f}s ({t_sel:.1f} ms) | analyze: {t_ana:.1f} ms | 30s render: {t_prev:.1f} ms")
        print(f"  Plan EQ: [{eq_str}] | Comp ratio={plan.comp_ratio:.2f}:1 | Side delta={plan.side_gain_delta_db:+.1f} dB")
        print(f"  Input : LUFS={plan.input_lufs:.2f}, Crest={plan.input_crest_db:.2f} dB, Side={plan.input_side_ratio_db:.2f} dB, r={plan.input_correlation:.2f}")
        print(f"  Output: LUFS={out_lufs:.2f}, Crest={out_crest:.2f} dB, Side={out_side:.2f} dB, r={out_corr:.2f}")
        print(f"  QA Gate (24-bit WAV re-read): {'PASS' if qa_ok else 'FAIL'} -> {qa_info}")

    # Intensity sweep sanity check on track 1 (0%, 35%, 70%, 100%)
    print("\n=== Intensity Sweep Check (01_muddy_quiet_acoustic, Balanced, -14 LUFS / -1 dBTP) ===")
    t1_audio = next(iter(tracks.values()))
    _, prev1 = select_preview_segment(t1_audio, sr, 30.0)
    plan1 = analyze(t1_audio, sr, profiles["Balanced"])
    for pct in [0.0, 0.35, 0.70, 1.0]:
        t_s = time.perf_counter()
        y = render(prev1, sr, plan1, intensity=pct, stereo_enhance=True, target_lufs=-14.0, target_dbtp=-1.0)
        ms = (time.perf_counter() - t_s) * 1000.0
        _, lufs, crest, side, corr = measure_descriptors(y, sr)
        tp = measure_true_peak_dbtp(y, sr)
        print(f"  intensity={int(pct*100):3d}% | render={ms:6.1f} ms | LUFS={lufs:6.2f} | dBTP={tp:6.2f} | Crest={crest:5.2f} dB | r={corr:.2f}")

    # Full 3.5-minute (210s) track CPU timing benchmark
    print("\n=== Full 3.5-Minute (210s) Stereo 48 kHz Track Benchmark ===")
    full_track = np.tile(t1_audio, (5, 1))[: int(210 * sr)]
    t_f0 = time.perf_counter()
    start_f, _ = select_preview_segment(full_track, sr, 30.0)
    t_fsel = (time.perf_counter() - t_f0) * 1000.0
    t_f1 = time.perf_counter()
    plan_f = analyze(full_track, sr, profiles["Punchy"])
    t_fana = (time.perf_counter() - t_f1) * 1000.0
    t_f2 = time.perf_counter()
    full_out = render(full_track, sr, plan_f, intensity=0.7, stereo_enhance=True, target_lufs=-14.0, target_dbtp=-1.0)
    t_fren = (time.perf_counter() - t_f2) * 1000.0
    full_path = out_dir / "full_210s_benchmark.wav"
    sf.write(full_path, full_out, sr, subtype="PCM_24")
    ok_f, qa_f = qa_gate(full_path, len(full_track), sr, -14.0, -1.0)
    print(f"  210s select={t_fsel:.1f} ms (start={start_f:.1f}s) | analyze={t_fana:.1f} ms | full render={t_fren:.1f} ms | QA={'PASS' if ok_f else 'FAIL'} {qa_f}")


if __name__ == "__main__":
    main()
