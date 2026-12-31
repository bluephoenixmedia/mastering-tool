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
