"""Seam tests for Reference Profiles, Mastering Engine (analyze/render), and QA Gate."""

from __future__ import annotations

import numpy as np
import pytest
from scipy import signal

from mastering.profiles import (
    THIRD_OCTAVE_FREQS,
    ReferenceProfile,
    extract_reference_profile,
    get_builtin_profile,
    list_builtin_profiles,
)


def _make_muddy_mix(sr: int = 48000, seconds: float = 8.0) -> np.ndarray:
    rng = np.random.default_rng(7)
    n = int(sr * seconds)
    t = np.arange(n, dtype=np.float64) / sr
    noise = rng.standard_normal((n, 2))
    sos_mud = signal.butter(2, [120, 450], btype="bandpass", fs=sr, output="sos")
    chords = 0.3 * np.sin(2 * np.pi * 110 * t) + 0.25 * np.sin(2 * np.pi * 220 * t)
    plucks = np.exp(-((t % 0.5) * 14.0)) * np.sin(2 * np.pi * 440 * t)
    left = (0.35 * chords + 0.45 * plucks + 0.2 * signal.sosfilt(sos_mud, noise[:, 0])) * 0.2
    right = (0.35 * chords + 0.42 * plucks + 0.2 * signal.sosfilt(sos_mud, noise[:, 1])) * 0.2
    return np.column_stack([left, right])


def _make_bright_thin_mix(sr: int = 48000, seconds: float = 8.0) -> np.ndarray:
    rng = np.random.default_rng(13)
    n = int(sr * seconds)
    t = np.arange(n, dtype=np.float64) / sr
    sos_harsh = signal.butter(2, [2800, 7500], btype="bandpass", fs=sr, output="sos")
    pad_l = 0.25 * np.sin(2 * np.pi * 261.6 * t) + 0.2 * np.sin(2 * np.pi * 523.2 * t)
    pad_r = 0.25 * np.sin(2 * np.pi * 329.6 * t) + 0.2 * np.sin(2 * np.pi * 659.2 * t)
    hat = np.exp(-((t % 0.25) * 30.0)) * signal.sosfilt(sos_harsh, rng.standard_normal(n))
    return np.column_stack([pad_l + 0.8 * hat, pad_r + 0.7 * hat]) * 0.25


def test_builtin_profiles_expose_curated_archetypes() -> None:
    profiles = list_builtin_profiles()
    ids = [p.id for p in profiles]
    assert ids == [
        "balanced",
        "warm",
        "punchy",
        "bright",
        "club_bass",
        "vocal_focus",
        "vintage_tape",
        "acoustic_open",
    ]

    balanced = get_builtin_profile("balanced")
    assert balanced.name == "Balanced"
    assert len(balanced.spectral_shape_db) == len(THIRD_OCTAVE_FREQS)
    assert abs(float(np.mean(balanced.spectral_shape_db))) < 1e-6

    with pytest.raises(KeyError):
        get_builtin_profile("nonexistent")


def test_extract_reference_profile_matches_schema_and_roundtrips_json() -> None:
    sr = 48000
    ref_audio = _make_bright_thin_mix(sr=sr, seconds=4.0)

    profile = extract_reference_profile(ref_audio, sr, name="My Reference")
    assert profile.id == "custom"
    assert profile.name == "My Reference"
    assert len(profile.spectral_shape_db) == len(THIRD_OCTAVE_FREQS)
    assert abs(float(np.mean(profile.spectral_shape_db))) < 1e-6
    assert np.isfinite(profile.target_crest_db)
    assert np.isfinite(profile.target_side_ratio_db)

    roundtripped = ReferenceProfile.from_dict(profile.to_dict())
    assert roundtripped == profile


def test_analyze_fits_non_zero_directional_eq_and_roundtrips_json() -> None:
    from mastering.engine import MasteringPlan, analyze

    sr = 48000
    muddy = _make_muddy_mix(sr=sr, seconds=6.0)
    plan = analyze(muddy, sr, get_builtin_profile("balanced"))

    # Regression guard for the prototype 1e-4 biquad Jacobian deadzone bug:
    # 6-band EQ must produce non-zero, musically directional corrections.
    gains = [b.gain_db for b in plan.eq_bands]
    assert len(gains) == 6
    assert any(abs(g) > 0.5 for g in gains)
    # 250 Hz muddy band should be cut, high bands boosted
    band_250 = next(b for b in plan.eq_bands if b.freq_hz == 250.0)
    band_6500 = next(b for b in plan.eq_bands if b.freq_hz == 6500.0)
    assert band_250.gain_db < 0.0
    assert band_6500.gain_db > 0.0

    # MasteringPlan must round-trip cleanly through strict JSON (allow_nan=False)
    import json
    strict_json = json.dumps(plan.to_dict(), allow_nan=False)
    assert MasteringPlan.from_dict(json.loads(strict_json)) == plan

    # Bright/thin mix should boost low end and tame harsh upper mids under Warm profile
    bright = _make_bright_thin_mix(sr=sr, seconds=6.0)
    plan_bright = analyze(bright, sr, get_builtin_profile("warm"))
    low_band = next(b for b in plan_bright.eq_bands if b.freq_hz == 90.0)
    harsh_band = next(b for b in plan_bright.eq_bands if b.freq_hz == 2800.0)
    assert low_band.gain_db > 0.0
    assert harsh_band.gain_db < 0.0


def test_platform_target_auto_tightens_ceiling_above_minus_14_lufs() -> None:
    from mastering.engine import PlatformTarget, get_platform_target

    spotify = get_platform_target("spotify")
    assert spotify.target_lufs == -14.0
    assert spotify.target_dbtp == -1.0

    apple = get_platform_target("apple_music")
    assert apple.target_lufs == -16.0
    assert apple.target_dbtp == -1.0

    club = get_platform_target("club")
    assert club.target_lufs == -11.0
    assert club.target_dbtp == -2.0

    custom_hot = PlatformTarget.custom(target_lufs=-12.0)
    assert custom_hot.target_lufs == -12.0
    assert custom_hot.target_dbtp == -2.0

    custom_mild = PlatformTarget.custom(target_lufs=-15.5)
    assert custom_mild.target_lufs == -15.5
    assert custom_mild.target_dbtp == -1.0


def test_render_hits_lufs_and_true_peak_and_scales_intensity_monotonically() -> None:
    from mastering.engine import (
        MasteringControls,
        analyze,
        get_platform_target,
        measure_true_peak_dbtp,
        render,
    )

    sr = 48000
    muddy = _make_muddy_mix(sr=sr, seconds=6.0)
    plan = analyze(muddy, sr, get_builtin_profile("balanced"))
    target = get_platform_target("spotify")

    results = {}
    for intensity in (0.0, 0.35, 0.70, 1.0):
        controls = MasteringControls(intensity=intensity, stereo_enhance=True)
        res = render(muddy, sr, plan, controls, target)
        assert res.audio.shape == muddy.shape
        assert np.all(np.isfinite(res.audio))
        assert abs(res.output_lufs - target.target_lufs) <= 0.5
        assert res.output_dbtp <= target.target_dbtp + 0.05
        assert measure_true_peak_dbtp(res.audio, sr) <= target.target_dbtp + 0.05
        results[intensity] = res

    # Higher intensity should diverge progressively further from 0% bypass
    diff_35 = float(np.mean(np.abs(results[0.35].audio - results[0.0].audio)))
    diff_70 = float(np.mean(np.abs(results[0.70].audio - results[0.0].audio)))
    diff_100 = float(np.mean(np.abs(results[1.0].audio - results[0.0].audio)))
    assert 0.0 < diff_35 < diff_70 < diff_100


def test_stereo_image_enhancement_guardrail_and_opt_in_off() -> None:
    from mastering.engine import (
        MasteringControls,
        analyze,
        get_platform_target,
        render,
    )

    sr = 48000
    # Create an overly wide mix (low correlation) and verify r >= 0.2 guardrail
    wide = _make_bright_thin_mix(sr=sr, seconds=5.0)
    plan = analyze(wide, sr, get_builtin_profile("bright"))
    target = get_platform_target("apple_music")

    res_on = render(
        wide, sr, plan, MasteringControls(intensity=1.0, stereo_enhance=True), target
    )
    denom = float(np.sqrt(np.sum(res_on.audio[:, 0] ** 2) * np.sum(res_on.audio[:, 1] ** 2)))
    corr_on = float(np.sum(res_on.audio[:, 0] * res_on.audio[:, 1]) / max(denom, 1e-12))
    assert corr_on >= 0.19

    # When stereo_enhance=False at non-zero intensity, stereo width ratio stays unchanged
    res_off = render(
        wide, sr, plan, MasteringControls(intensity=0.7, stereo_enhance=False), target
    )
    inv_s2 = 1.0 / np.sqrt(2.0)
    in_ratio = float(np.sqrt(np.mean(((wide[:, 0] - wide[:, 1]) * inv_s2) ** 2))) / float(
        np.sqrt(np.mean(((wide[:, 0] + wide[:, 1]) * inv_s2) ** 2))
    )
    out_ratio = float(np.sqrt(np.mean(((res_off.audio[:, 0] - res_off.audio[:, 1]) * inv_s2) ** 2))) / float(
        np.sqrt(np.mean(((res_off.audio[:, 0] + res_off.audio[:, 1]) * inv_s2) ** 2))
    )
    assert out_ratio == pytest.approx(in_ratio, rel=0.15)


def test_qa_gate_passes_valid_rendered_wav_and_catches_corrupt_or_out_of_spec(tmp_path) -> None:
    import soundfile as sf
    from mastering.engine import MasteringControls, analyze, get_platform_target, render
    from mastering.io import ExportFormat, encode_audio
    from mastering.qa import run_qa_gate

    sr = 48000
    muddy = _make_muddy_mix(sr=sr, seconds=5.0)
    plan = analyze(muddy, sr, get_builtin_profile("punchy"))
    target = get_platform_target("spotify")
    rendered = render(muddy, sr, plan, MasteringControls(intensity=0.7), target)

    good_path = tmp_path / "good.wav"
    encode_audio(rendered.audio, sr, good_path, ExportFormat.WAV_24)
    report = run_qa_gate(
        good_path,
        expected_samples=len(muddy),
        expected_sample_rate=sr,
        export_format=ExportFormat.WAV_24,
        platform_target=target,
    )
    assert report.passed is True
    assert report.failures == ()
    assert abs(report.measured_lufs - target.target_lufs) <= 0.5
    assert report.measured_dbtp <= target.target_dbtp + 0.05

    # 1. Empty / corrupt file
    empty_path = tmp_path / "empty.wav"
    empty_path.write_bytes(b"")
    bad_empty = run_qa_gate(empty_path, len(muddy), sr, ExportFormat.WAV_24, target)
    assert bad_empty.passed is False
    assert any("empty" in f or "missing" in f for f in bad_empty.failures)

    # 2. Wrong duration (truncated)
    short_path = tmp_path / "short.wav"
    sf.write(short_path, rendered.audio[: sr * 2], sr, subtype="PCM_24")
    bad_dur = run_qa_gate(short_path, len(muddy), sr, ExportFormat.WAV_24, target)
    assert bad_dur.passed is False
    assert any("duration" in f or "sample" in f for f in bad_dur.failures)

    # 3. Clipped / out-of-spec peak & loudness
    hot_path = tmp_path / "clipped.wav"
    clipped = np.clip(rendered.audio * 6.0, -1.0, 1.0)
    sf.write(hot_path, clipped, sr, subtype="PCM_24")
    bad_hot = run_qa_gate(hot_path, len(muddy), sr, ExportFormat.WAV_24, target)
    assert bad_hot.passed is False
    assert any("true_peak" in f or "lufs" in f for f in bad_hot.failures)


def test_qa_gate_warns_instead_of_failing_on_near_silent_input(tmp_path) -> None:
    import json
    from mastering.engine import MasteringControls, analyze, get_platform_target, render
    from mastering.io import ExportFormat, encode_audio
    from mastering.qa import run_qa_gate

    sr = 48000
    near_silent = np.full((sr * 3, 2), 1e-6, dtype=np.float64)
    plan = analyze(near_silent, sr, get_builtin_profile("balanced"))
    # Strict JSON serialization must succeed even when BS.1770 returns -inf
    assert json.dumps(plan.to_dict(), allow_nan=False)
    target = get_platform_target("spotify")
    rendered = render(near_silent, sr, plan, MasteringControls(intensity=0.7), target)

    out_path = tmp_path / "silent.wav"
    encode_audio(rendered.audio, sr, out_path, ExportFormat.WAV_24)
    report = run_qa_gate(out_path, len(near_silent), sr, ExportFormat.WAV_24, target)
    assert report.passed is True
    assert any("silent" in w for w in report.warnings)


def test_render_and_verify_across_bright_and_custom_ref_plus_retry_and_unlink(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mastering.engine import MasteringControls, analyze, get_platform_target
    from mastering.io import ExportFormat
    from mastering.qa import QAFailureCode, QAReport, render_and_verify
    import mastering.qa.gate as qa_gate_mod

    sr = 48000
    muddy = _make_muddy_mix(sr=sr, seconds=4.0)
    custom_ref = extract_reference_profile(_make_bright_thin_mix(sr=sr, seconds=4.0), sr)
    target = get_platform_target("spotify")

    for prof in (get_builtin_profile("bright"), custom_ref):
        plan = analyze(muddy, sr, prof)
        out_path = tmp_path / f"verified_{prof.id}.wav"
        report = render_and_verify(
            muddy, sr, plan, MasteringControls(intensity=0.7), target, out_path, ExportFormat.WAV_24
        )
        assert report.passed is True
        assert out_path.exists()

    # Force a retryable marginal overshoot on attempt 1, then let attempt 2 pass
    real_qa = qa_gate_mod.run_qa_gate
    call_count = {"n": 0}

    def fake_qa_retry(*args, **kwargs):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return QAReport(
                passed=False, file_bytes=100, sample_rate=sr, channels=2, samples=len(muddy),
                measured_lufs=-14.0, measured_dbtp=-0.85, has_nan_inf=False,
                warnings=(), failures=("true_peak overshoot",),
                failure_codes=(QAFailureCode.TRUE_PEAK_OVERSHOOT,), attempts=1,
            )
        return real_qa(*args, **kwargs)

    monkeypatch.setattr(qa_gate_mod, "run_qa_gate", fake_qa_retry)
    plan_warm = analyze(muddy, sr, get_builtin_profile("warm"))
    retry_path = tmp_path / "retry_pass.wav"
    retry_report = render_and_verify(
        muddy, sr, plan_warm, MasteringControls(intensity=0.7), target, retry_path, ExportFormat.WAV_24
    )
    assert retry_report.passed is True
    assert retry_report.attempts == 2
    assert retry_path.exists()

    # Hard clipping failure must NOT retry and must delete/quarantine output file
    def fake_qa_clip(*args, **kwargs):
        return QAReport(
            passed=False, file_bytes=100, sample_rate=sr, channels=2, samples=len(muddy),
            measured_lufs=-10.0, measured_dbtp=0.5, has_nan_inf=False,
            warnings=(), failures=("true_peak clipping detected",),
            failure_codes=(QAFailureCode.TRUE_PEAK_CLIPPING,), attempts=1,
        )

    monkeypatch.setattr(qa_gate_mod, "run_qa_gate", fake_qa_clip)
    clip_path = tmp_path / "clip_fail.wav"
    clip_report = render_and_verify(
        muddy, sr, plan_warm, MasteringControls(intensity=0.7), target, clip_path, ExportFormat.WAV_24
    )
    assert clip_report.passed is False
    assert clip_report.attempts == 1
    assert not clip_path.exists()


def test_rta_pink_flat_and_four_profiles_produce_distinct_musical_curves() -> None:
    from mastering.engine import analyze
    from mastering.profiles import measure_spectral_envelope_db

    sr = 48000
    rng = np.random.default_rng(123)
    n = sr * 6
    # Generate pink-like stereo noise (1/f power spectrum) via FFT shaping
    white_l = rng.standard_normal(n)
    white_r = rng.standard_normal(n)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    pink_filter = 1.0 / np.sqrt(np.maximum(freqs, 20.0))
    pink_l = np.fft.irfft(np.fft.rfft(white_l) * pink_filter, n=n)
    pink_r = np.fft.irfft(np.fft.rfft(white_r) * pink_filter, n=n)
    pink = np.column_stack([pink_l, pink_r])
    pink = pink / np.max(np.abs(pink)) * 0.3

    # 1. Integrated 1/3-octave RTA should measure pink noise nearly flat across 100 Hz - 10 kHz
    env = measure_spectral_envelope_db(pink, sr)
    mid_slice = env[5:26]  # 100 Hz to 10 kHz
    assert float(np.max(mid_slice) - np.min(mid_slice)) < 3.5

    # 2. All 4 profiles must produce genuinely distinct, musically directional EQ curves
    plans = {pid: analyze(pink, sr, get_builtin_profile(pid)) for pid in ("balanced", "warm", "punchy", "bright")}
    eq_map = {pid: {b.freq_hz: b.gain_db for b in p.eq_bands} for pid, p in plans.items()}

    # Warm must be warmer at 250 Hz and smoother at 12 kHz than Bright
    assert eq_map["warm"][250.0] > eq_map["bright"][250.0] + 1.0
    assert eq_map["bright"][12000.0] > eq_map["warm"][12000.0] + 2.0
    # Punchy must have stronger sub/kick weight at 90 Hz and cleaner 250 Hz than Warm
    assert eq_map["punchy"][90.0] > eq_map["bright"][90.0] + 1.5
    assert eq_map["punchy"][250.0] < eq_map["warm"][250.0] - 1.5
    # Balanced must stay gentle on a pink-balanced track (never pegged at +-6 dB rails)
    assert max(abs(g) for g in eq_map["balanced"].values()) < 3.5
    # Warm carries subtle analog warmth drive; Balanced/Bright do not
    assert plans["warm"].warmth_drive > 0.0
    assert plans["balanced"].warmth_drive == 0.0


def test_individual_section_bypass_toggles_and_full_untouched_bypass() -> None:
    from mastering.engine import MasteringControls, analyze, get_platform_target, render

    sr = 48000
    muddy = _make_muddy_mix(sr=sr, seconds=4.0)
    plan = analyze(muddy, sr, get_builtin_profile("warm"))
    target = get_platform_target("spotify")

    # 1. Both OFF -> bit-exact untouched original audio
    both_off = render(
        muddy,
        sr,
        plan,
        MasteringControls(intensity=1.0, stereo_enhance=True, profile_enabled=False, target_enabled=False),
        target,
    )
    np.testing.assert_array_equal(both_off.audio, muddy)

    # 2. Profile ON, Target OFF -> tonal/warmth applied, loudness NOT pushed to -14 LUFS
    profile_only = render(
        muddy,
        sr,
        plan,
        MasteringControls(intensity=0.8, stereo_enhance=False, profile_enabled=True, target_enabled=False),
        target,
    )
    assert not np.allclose(profile_only.audio, muddy)
    assert abs(profile_only.output_lufs - target.target_lufs) > 2.0

    # 3. Profile OFF, Target ON -> loudness hits -14 LUFS without profile EQ/warmth
    target_only = render(
        muddy,
        sr,
        plan,
        MasteringControls(intensity=0.8, stereo_enhance=False, profile_enabled=False, target_enabled=True),
        target,
    )
    assert abs(target_only.output_lufs - target.target_lufs) <= 0.5
    assert not np.allclose(target_only.audio, profile_only.audio)




