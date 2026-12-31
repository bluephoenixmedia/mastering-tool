"""Two-phase Mastering Engine pipeline: analyze() -> MasteringPlan -> render()."""

from __future__ import annotations

import math

import numpy as np
import pyloudnorm as pyln
from scipy import optimize, signal

from mastering.engine.dsp import (
    apply_analog_warmth,
    apply_bus_compressor,
    apply_stereo_width,
    apply_true_peak_limiter,
    biquad_sos,
    eq_chain_response_db,
    measure_true_peak_dbtp,
)
from mastering.engine.types import (
    EQBand,
    MasteringControls,
    MasteringPlan,
    PlatformTarget,
    RenderResult,
)
from mastering.profiles import (
    THIRD_OCTAVE_FREQS,
    ReferenceProfile,
    measure_spectral_envelope_db,
)

_EQ_BAND_LAYOUT: tuple[tuple[str, float, float], ...] = (
    ("low_shelf", 90.0, 0.707),
    ("peak", 250.0, 1.0),
    ("peak", 900.0, 1.0),
    ("peak", 2800.0, 1.1),
    ("peak", 6500.0, 1.1),
    ("high_shelf", 12000.0, 0.707),
)
_THIRD_OCTAVE_ARRAY = np.array(THIRD_OCTAVE_FREQS, dtype=np.float64)


def analyze(
    audio: np.ndarray,
    sample_rate: int,
    reference_profile: ReferenceProfile,
) -> MasteringPlan:
    """Phase 1: Measure input stereo audio and emit a serializable MasteringPlan."""
    band_db = measure_spectral_envelope_db(audio, sample_rate)
    ref_shape = np.array(reference_profile.spectral_shape_db, dtype=np.float64)
    # Apply gentle, musical tonal-balance correction (bounded to +-2.2 dB for built-ins)
    max_corr = 5.0 if reference_profile.id == "custom" else 2.2
    target_delta_db = np.clip(
        (ref_shape - band_db) * reference_profile.match_strength, -max_corr, max_corr
    )

    def residuals(gains: np.ndarray) -> np.ndarray:
        bands = [
            EQBand(kind, freq, q, float(g))
            for (kind, freq, q), g in zip(_EQ_BAND_LAYOUT, gains)
        ]
        response = eq_chain_response_db(bands, _THIRD_OCTAVE_ARRAY, sample_rate)
        response -= float(np.mean(response))
        return np.concatenate([response - target_delta_db, 0.25 * gains])

    fit = optimize.least_squares(
        residuals,
        x0=np.zeros(len(_EQ_BAND_LAYOUT), dtype=np.float64),
        bounds=(-max_corr, max_corr),
        max_nfev=80,
    )
    voicing = reference_profile.eq_voicing_db
    if len(voicing) != len(_EQ_BAND_LAYOUT):
        voicing = (0.0,) * len(_EQ_BAND_LAYOUT)
    eq_bands = tuple(
        EQBand(kind, freq, q, float(np.clip(g + v, -6.0, 6.0)))
        for (kind, freq, q), g, v in zip(_EQ_BAND_LAYOUT, fit.x, voicing)
    )

    meter = pyln.Meter(sample_rate)
    raw_input_lufs = float(meter.integrated_loudness(audio))
    input_lufs = raw_input_lufs if math.isfinite(raw_input_lufs) else None

    rms = float(np.sqrt(np.mean(audio ** 2)))
    peak = float(np.max(np.abs(audio)))
    input_crest_db = 20.0 * math.log10(max(peak, 1e-12) / max(rms, 1e-12))

    crest_delta = max(0.0, input_crest_db - reference_profile.target_crest_db)
    comp_ratio = float(np.clip(1.0 + 0.22 * crest_delta, 1.1, 2.5))
    rms_db = 20.0 * math.log10(max(rms, 1e-12))
    comp_threshold_db = float(rms_db - 2.0)

    inv_s2 = 1.0 / math.sqrt(2.0)
    mid = (audio[:, 0] + audio[:, 1]) * inv_s2
    side = (audio[:, 0] - audio[:, 1]) * inv_s2
    rms_m = float(np.sqrt(np.mean(mid ** 2)))
    rms_s = float(np.sqrt(np.mean(side ** 2)))
    input_side_ratio_db = 20.0 * math.log10(max(rms_s, 1e-12) / max(rms_m, 1e-12))
    side_gain_delta_db = float(
        np.clip(reference_profile.target_side_ratio_db - input_side_ratio_db, -3.0, 3.0)
    )

    denom = float(np.sqrt(np.sum(audio[:, 0] ** 2) * np.sum(audio[:, 1] ** 2)))
    input_correlation = float(np.sum(audio[:, 0] * audio[:, 1]) / max(denom, 1e-12))

    return MasteringPlan(
        profile_id=reference_profile.id,
        profile_name=reference_profile.name,
        eq_bands=eq_bands,
        comp_threshold_db=comp_threshold_db,
        comp_ratio=comp_ratio,
        comp_attack_ms=reference_profile.comp_attack_ms,
        comp_release_ms=reference_profile.comp_release_ms,
        comp_knee_db=4.0,
        side_gain_delta_db=side_gain_delta_db,
        warmth_drive=reference_profile.warmth_drive,
        input_lufs=input_lufs,
        input_crest_db=input_crest_db,
        input_side_ratio_db=input_side_ratio_db,
        input_correlation=input_correlation,
        input_spectrum_db=tuple(round(float(v), 2) for v in band_db),
        reference_spectrum_db=tuple(round(float(v), 2) for v in ref_shape),
    )


def render(
    audio: np.ndarray,
    sample_rate: int,
    plan: MasteringPlan,
    controls: MasteringControls,
    platform_target: PlatformTarget,
) -> RenderResult:
    """Phase 2: Apply parameter-delta scaled DSP and pipeline-owned loudness/true-peak limiting."""
    alpha = float(np.clip(controls.intensity, 0.0, 1.0))
    processed = audio.astype(np.float64, copy=True)

    if controls.profile_enabled and alpha > 0.0:
        sos = np.vstack([
            biquad_sos(b.kind, b.freq_hz, b.q, alpha * b.gain_db, sample_rate)
            for b in plan.eq_bands
        ])
        processed = signal.sosfilt(sos, processed, axis=0)

        scaled_ratio = 1.0 + alpha * (plan.comp_ratio - 1.0)
        processed = apply_bus_compressor(
            processed,
            sample_rate,
            threshold_db=plan.comp_threshold_db,
            ratio=scaled_ratio,
            attack_ms=plan.comp_attack_ms,
            release_ms=plan.comp_release_ms,
            knee_db=plan.comp_knee_db,
        )

        if plan.warmth_drive > 0.0:
            processed = apply_analog_warmth(processed, alpha * plan.warmth_drive)

    if controls.target_enabled and controls.stereo_enhance and alpha > 0.0:
        processed = apply_stereo_width(
            processed, sample_rate, alpha * plan.side_gain_delta_db
        )

    meter = pyln.Meter(sample_rate)
    out = processed
    if controls.target_enabled:
        for _ in range(3):
            cur_lufs = float(meter.integrated_loudness(out))
            if not math.isfinite(cur_lufs):
                break
            err_lu = platform_target.target_lufs - cur_lufs
            if abs(err_lu) < 0.08 and measure_true_peak_dbtp(out, sample_rate) <= platform_target.target_dbtp + 0.02:
                break
            out = out * (10.0 ** (err_lu / 20.0))
            out = apply_true_peak_limiter(out, sample_rate, ceiling_dbtp=platform_target.target_dbtp)

    final_lufs = float(meter.integrated_loudness(out))
    final_dbtp = measure_true_peak_dbtp(out, sample_rate)
    return RenderResult(
        audio=out,
        sample_rate=sample_rate,
        output_lufs=final_lufs,
        output_dbtp=final_dbtp,
    )
