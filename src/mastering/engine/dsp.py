"""Permissive DSP primitives: biquad EQ, Giannoulis bus compressor, M/S width, true-peak limiter."""

from __future__ import annotations

import math

import numpy as np
import soxr
from scipy import ndimage, signal

from mastering.engine.types import EQBand


def biquad_sos(kind: str, freq_hz: float, q: float, gain_db: float, sample_rate: int) -> np.ndarray:
    """Return a 1x6 SOS biquad row (Bristow-Johnson Audio EQ Cookbook).

    Bypass guard stays at 1e-12 (never 1e-4) so finite-difference least_squares
    Jacobians (diff_step ~ 1.49e-8) never collapse to zero.
    """
    if abs(gain_db) < 1e-12:
        return np.array([[1.0, 0.0, 0.0, 1.0, 0.0, 0.0]], dtype=np.float64)

    a_amp = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * math.pi * min(freq_hz, 0.45 * sample_rate) / sample_rate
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
        raise ValueError(f"Unsupported biquad kind: '{kind}'")

    return np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)


def eq_chain_response_db(bands: list[EQBand], freqs_hz: np.ndarray, sample_rate: int) -> np.ndarray:
    """Evaluate combined magnitude response (dB) of an EQ band cascade."""
    sos = np.vstack([biquad_sos(b.kind, b.freq_hz, b.q, b.gain_db, sample_rate) for b in bands])
    _, response = signal.sosfreqz(sos, worN=freqs_hz, fs=sample_rate)
    return 20.0 * np.log10(np.maximum(np.abs(response), 1e-12))


def measure_true_peak_dbtp(audio: np.ndarray, sample_rate: int, quality: str = "MQ") -> float:
    """4x oversampled true-peak measurement per ITU-R BS.1770-4 Annex 2."""
    upsampled = soxr.resample(audio, sample_rate, sample_rate * 4, quality=quality)
    peak = float(np.max(np.abs(upsampled)))
    return 20.0 * math.log10(max(peak, 1e-12))


def apply_bus_compressor(
    audio: np.ndarray,
    sample_rate: int,
    threshold_db: float,
    ratio: float,
    attack_ms: float,
    release_ms: float,
    knee_db: float,
) -> np.ndarray:
    """Stereo-linked log-domain feed-forward bus compressor (Giannoulis et al., JAES 2012)."""
    if ratio <= 1.01:
        return audio

    sidechain = np.maximum(np.abs(audio[:, 0]), np.abs(audio[:, 1]))
    sc_db = 20.0 * np.log10(np.maximum(sidechain, 1e-12))

    over = sc_db - threshold_db
    half_knee = 0.5 * knee_db
    gr_inst = np.zeros_like(sc_db)
    in_knee = (over > -half_knee) & (over < half_knee)
    above = over >= half_knee
    slope = (1.0 / ratio) - 1.0
    gr_inst[in_knee] = slope * ((over[in_knee] + half_knee) ** 2) / (2.0 * knee_db)
    gr_inst[above] = slope * over[above]

    ctrl_hop = max(1, int(sample_rate * 0.001))
    n_blocks = int(math.ceil(len(audio) / ctrl_hop))
    pad = n_blocks * ctrl_hop - len(audio)
    gr_ctrl = np.min(np.pad(gr_inst, (0, pad), mode="edge").reshape(n_blocks, ctrl_hop), axis=1)

    a_att = math.exp(-1.0 / max(attack_ms, 0.5))
    a_rel = math.exp(-1.0 / max(release_ms, 5.0))
    env = np.empty_like(gr_ctrl)
    level = 0.0
    for idx, sample_gr in enumerate(gr_ctrl):
        if sample_gr < level:
            level = a_att * level + (1.0 - a_att) * sample_gr
        else:
            level = a_rel * level + (1.0 - a_rel) * sample_gr
        env[idx] = level

    gr_smooth = np.repeat(env, ctrl_hop)[: len(audio)]
    gain_lin = 10.0 ** (gr_smooth / 20.0)
    return audio * gain_lin[:, None]


def apply_stereo_width(
    audio: np.ndarray,
    sample_rate: int,
    side_gain_delta_db: float,
) -> np.ndarray:
    """Orthonormal M/S stereo width with 110 Hz Side HPF and r >= +0.2 correlation guardrail."""
    inv_s2 = 1.0 / math.sqrt(2.0)
    mid = (audio[:, 0] + audio[:, 1]) * inv_s2
    side = (audio[:, 0] - audio[:, 1]) * inv_s2

    sos_hp = signal.butter(2, 110.0, btype="highpass", fs=sample_rate, output="sos")
    side_hi = signal.sosfilt(sos_hp, side)

    gain_lin = 10.0 ** (side_gain_delta_db / 20.0)
    side_candidate = side_hi * gain_lin

    # Enforce stereo correlation r = (E_M - E_S) / (E_M + E_S) >= +0.2 => E_S <= (2/3) E_M
    energy_m = float(np.sum(mid ** 2))
    energy_s = float(np.sum(side_candidate ** 2))
    max_energy_s = (2.0 / 3.0) * energy_m
    if energy_s > max_energy_s and energy_s > 1e-12:
        scale = math.sqrt(max(max_energy_s, 1e-12) / energy_s)
        side_out = side_candidate * scale
    else:
        side_out = side_candidate

    left = (mid + side_out) * inv_s2
    right = (mid - side_out) * inv_s2
    return np.column_stack([left, right])


def apply_analog_warmth(audio: np.ndarray, drive: float) -> np.ndarray:
    """Subtle asymmetric soft-saturation adding musical even/odd harmonic body."""
    if drive <= 1e-4:
        return audio
    # Normalize around RMS so saturation behaves consistently across quiet/loud inputs
    rms = float(np.sqrt(np.mean(audio ** 2)))
    if rms < 1e-6:
        return audio
    scale = 0.25 / rms
    x = audio * scale
    k = 1.0 + 2.5 * drive
    # Slight DC-blocked asymmetry generates subtle warm 2nd harmonic
    sat = (np.tanh(k * (x + 0.08 * drive)) - math.tanh(k * 0.08 * drive)) / math.tanh(k)
    blended = (1.0 - 0.35 * drive) * x + (0.35 * drive) * sat
    return blended / scale


def apply_true_peak_limiter(
    audio: np.ndarray,
    sample_rate: int,
    ceiling_dbtp: float,
    lookahead_ms: float = 3.0,
    release_ms: float = 60.0,
) -> np.ndarray:
    """4x oversampled true-peak lookahead brickwall limiter."""
    ceiling_lin = 10.0 ** (ceiling_dbtp / 20.0)
    if float(np.max(np.abs(audio))) < ceiling_lin * 0.7:
        return audio

    upsampled = soxr.resample(audio, sample_rate, sample_rate * 4, quality="MQ")
    if float(np.max(np.abs(upsampled))) <= ceiling_lin:
        return audio

    n_orig = len(audio)
    up_trim = upsampled[: n_orig * 4]
    if len(up_trim) < n_orig * 4:
        up_trim = np.pad(up_trim, ((0, n_orig * 4 - len(up_trim)), (0, 0)))
    tp_env = np.max(np.abs(up_trim.reshape(n_orig, 4, 2)), axis=(1, 2))

    la_samples = max(1, int(sample_rate * lookahead_ms / 1000.0))
    held_peak = ndimage.maximum_filter1d(tp_env, size=la_samples, mode="nearest")
    req_gain = np.minimum(1.0, ceiling_lin / np.maximum(held_peak, 1e-12))

    ctrl_hop = max(1, int(sample_rate * 0.0005))
    n_blocks = int(math.ceil(n_orig / ctrl_hop))
    pad = n_blocks * ctrl_hop - n_orig
    g_ctrl = np.min(np.pad(req_gain, (0, pad), mode="edge").reshape(n_blocks, ctrl_hop), axis=1)

    a_rel = math.exp(-0.5 / max(release_ms, 5.0))
    env = np.empty_like(g_ctrl)
    current = 1.0
    for idx, target_g in enumerate(g_ctrl):
        if target_g < current:
            current = target_g
        else:
            current = a_rel * current + (1.0 - a_rel) * target_g
        env[idx] = current

    gain_smooth = np.minimum(req_gain, np.repeat(env, ctrl_hop)[:n_orig])
    k_len = max(3, int(sample_rate * 0.0005) | 1)
    win = np.hanning(k_len)
    win /= float(np.sum(win))
    gain_smooth = np.minimum(req_gain, np.convolve(gain_smooth, win, mode="same"))

    out = audio * gain_smooth[:, None]
    final_tp = measure_true_peak_dbtp(out, sample_rate, quality="MQ")
    if final_tp > ceiling_dbtp:
        out = out * (10.0 ** ((ceiling_dbtp - final_tp - 0.02) / 20.0))
    return out
