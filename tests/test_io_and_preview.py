"""Seam tests for Audio I/O (mastering.io) and Preview Segment selector (mastering.preview)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import soundfile as sf

from mastering.io import (
    AudioValidationError,
    ExportFormat,
    decode_audio,
    encode_audio,
)
from mastering.preview import select_preview_segment


def _sine_stereo(sr: int, seconds: float, freq_hz: float = 440.0) -> np.ndarray:
    t = np.arange(int(sr * seconds), dtype=np.float64) / sr
    left = 0.25 * np.sin(2.0 * np.pi * freq_hz * t)
    right = 0.25 * np.sin(2.0 * np.pi * (freq_hz * 1.25) * t)
    return np.column_stack([left, right])


def test_decode_mono_upmixes_to_float64_dual_mono_stereo(tmp_path: Path) -> None:
    sr = 48000
    t = np.arange(sr, dtype=np.float64) / sr
    mono = 0.2 * np.sin(2.0 * np.pi * 440.0 * t)
    wav_path = tmp_path / "mono.wav"
    sf.write(wav_path, mono, sr, subtype="PCM_24")

    decoded = decode_audio(wav_path)

    assert decoded.sample_rate == sr
    assert decoded.audio.dtype == np.float64
    assert decoded.audio.shape == (sr, 2)
    np.testing.assert_allclose(decoded.audio[:, 0], decoded.audio[:, 1], atol=1e-7)


def test_decode_rejects_multichannel_audio_over_two_channels(tmp_path: Path) -> None:
    sr = 48000
    surround = np.zeros((sr // 2, 6), dtype=np.float64)
    wav_path = tmp_path / "surround_5_1.wav"
    sf.write(wav_path, surround, sr, subtype="PCM_24")

    with pytest.raises(AudioValidationError, match="stereo"):
        decode_audio(wav_path)


@pytest.mark.parametrize("sr", [44100, 48000, 88200, 96000])
def test_decode_preserves_standard_sample_rates(tmp_path: Path, sr: int) -> None:
    stereo = _sine_stereo(sr, seconds=0.5)
    wav_path = tmp_path / f"rate_{sr}.wav"
    sf.write(wav_path, stereo, sr, subtype="PCM_24")

    decoded = decode_audio(wav_path)

    assert decoded.sample_rate == sr
    assert decoded.original_sample_rate == sr
    assert decoded.audio.shape == (int(sr * 0.5), 2)


def test_decode_resamples_low_sample_rate_to_48khz(tmp_path: Path) -> None:
    low_sr = 22050
    stereo = _sine_stereo(low_sr, seconds=1.0)
    wav_path = tmp_path / "low_sr.wav"
    sf.write(wav_path, stereo, low_sr, subtype="PCM_16")

    decoded = decode_audio(wav_path)

    assert decoded.original_sample_rate == low_sr
    assert decoded.sample_rate == 48000
    assert decoded.audio.shape[1] == 2
    assert abs(decoded.audio.shape[0] - 48000) <= 4


@pytest.mark.parametrize(
    ("export_format", "expected_ext"),
    [
        (ExportFormat.WAV_24, ".wav"),
        (ExportFormat.WAV_16, ".wav"),
        (ExportFormat.FLAC_24, ".flac"),
        (ExportFormat.OGG_OPUS, ".ogg"),
    ],
)
def test_encode_and_decode_roundtrip_patent_free_formats(
    tmp_path: Path,
    export_format: ExportFormat,
    expected_ext: str,
) -> None:
    sr = 48000
    stereo = _sine_stereo(sr, seconds=1.0)
    out_path = tmp_path / f"export_{export_format.value}{expected_ext}"

    written = encode_audio(stereo, sr, out_path, export_format)
    assert written == out_path
    assert out_path.exists() and out_path.stat().st_size > 0

    decoded = decode_audio(out_path)
    assert decoded.sample_rate == sr
    assert decoded.audio.shape[1] == 2
    if export_format in (ExportFormat.WAV_24, ExportFormat.WAV_16, ExportFormat.FLAC_24):
        assert decoded.audio.shape[0] == stereo.shape[0]
        np.testing.assert_allclose(decoded.audio, stereo, atol=1e-3)
    else:
        # OGG/OPUS has small codec pre-skip/padding tolerance
        assert abs(decoded.audio.shape[0] - stereo.shape[0]) <= sr * 0.05


def test_decode_additional_native_formats_aiff_vorbis_mp3(tmp_path: Path) -> None:
    sr = 48000
    stereo = _sine_stereo(sr, seconds=0.5)

    for filename, fmt, subtype in [
        ("track.aiff", "AIFF", "PCM_24"),
        ("track.ogg", "OGG", "VORBIS"),
        ("track.mp3", "MP3", "MPEG_LAYER_III"),
    ]:
        path = tmp_path / filename
        sf.write(path, stereo, sr, format=fmt, subtype=subtype)
        decoded = decode_audio(path)
        assert decoded.sample_rate == sr
        assert decoded.audio.shape[1] == 2
        assert decoded.audio.dtype == np.float64


def test_decode_m4a_raises_clear_error_when_ffmpeg_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    m4a_path = tmp_path / "track.m4a"
    m4a_path.write_bytes(b"not-a-libsndfile-stream")
    monkeypatch.setattr("mastering.io.codec.shutil.which", lambda _: None)

    with pytest.raises(AudioValidationError, match="ffmpeg"):
        decode_audio(m4a_path)


def test_preview_segment_selects_loud_dynamic_chorus_region() -> None:
    sr = 48000
    duration_sec = 70.0
    n = int(sr * duration_sec)
    t = np.arange(n, dtype=np.float64) / sr

    # Quiet verse (0-25s), loud dynamic chorus (25-55s), quiet outro (55-70s)
    tone = np.sin(2.0 * np.pi * 220.0 * t) + 0.5 * np.sin(2.0 * np.pi * 880.0 * t)
    # Add dynamic rhythmic pulses inside chorus so local LRA + loudness both peak there
    chorus_mask = (t >= 25.0) & (t < 55.0)
    chorus_env = 0.2 + 0.6 * (0.5 * (1.0 + np.sin(2.0 * np.pi * 0.25 * t)))
    env = np.where(chorus_mask, chorus_env, 0.03)
    stereo = np.column_stack([tone * env, tone * env])

    segment = select_preview_segment(stereo, sr, duration_sec=30.0)

    assert segment.audio.shape == (int(30.0 * sr), 2)
    assert segment.duration_sec == pytest.approx(30.0)
    # Chosen 30s window should center squarely on the 25-55s chorus
    assert 20.0 <= segment.start_sec <= 30.0


def test_preview_segment_returns_full_audio_when_shorter_than_window() -> None:
    sr = 48000
    short = _sine_stereo(sr, seconds=12.0)

    segment = select_preview_segment(short, sr, duration_sec=30.0)

    assert segment.start_sec == 0.0
    assert segment.audio.shape == short.shape
    assert segment.duration_sec == pytest.approx(12.0)
    np.testing.assert_array_equal(segment.audio, short)


def test_preview_segment_supports_explicit_start_sec_override() -> None:
    sr = 48000
    stereo = _sine_stereo(sr, seconds=45.0)

    segment = select_preview_segment(stereo, sr, duration_sec=30.0, start_sec=10.0)

    assert segment.start_sec == pytest.approx(10.0)
    assert segment.audio.shape == (int(30.0 * sr), 2)
    s0 = int(10.0 * sr)
    np.testing.assert_array_equal(segment.audio, stereo[s0 : s0 + int(30.0 * sr)])

