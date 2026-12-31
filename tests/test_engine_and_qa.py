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


def test_builtin_profiles_expose_four_curated_archetypes() -> None:
    profiles = list_builtin_profiles()
    ids = [p.id for p in profiles]
    assert ids == ["balanced", "warm", "punchy", "bright"]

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
