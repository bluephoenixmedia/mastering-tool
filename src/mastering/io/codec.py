"""Permissive audio decoding, sample-rate normalization, and patent-free export."""

from __future__ import annotations

import dataclasses
import enum
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

MIN_STANDARD_SR = 44100
DEFAULT_RESAMPLE_SR = 48000
FFMPEG_FALLBACK_SUFFIXES = frozenset({".m4a", ".aac", ".mp4"})


class AudioValidationError(ValueError):
    """Raised when an audio file fails format, channel, or integrity validation."""


class ExportFormat(str, enum.Enum):
    WAV_24 = "wav24"
    WAV_16 = "wav16"
    FLAC_24 = "flac24"
    OGG_OPUS = "opus"


@dataclasses.dataclass(frozen=True)
class DecodedAudio:
    """2-channel float64 stereo PCM decoded at working sample rate."""

    audio: np.ndarray
    sample_rate: int
    original_sample_rate: int
    original_channels: int

    @property
    def duration_sec(self) -> float:
        return len(self.audio) / float(self.sample_rate)


def _decode_via_ffmpeg_fallback(path: Path) -> tuple[np.ndarray, int]:
    """Optional isolated LGPL FFmpeg subprocess decode fallback for M4A/AAC."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise AudioValidationError(
            f"Unsupported format '{path.suffix}': install an LGPL build of ffmpeg "
            "on PATH to decode M4A/AAC files, or convert to WAV/FLAC/OGG/MP3."
        )
    with tempfile.TemporaryDirectory(prefix="mastering_ffmpeg_") as tmp_dir:
        tmp_wav = Path(tmp_dir) / "decoded.wav"
        cmd = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(path),
            "-c:a",
            "pcm_f64le",
            str(tmp_wav),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not tmp_wav.exists():
            raise AudioValidationError(
                f"FFmpeg failed to decode '{path.name}': {proc.stderr.strip()}"
            )
        data, sr = sf.read(tmp_wav, dtype="float64", always_2d=True)
        return data, int(sr)


def decode_audio(path: Path | str) -> DecodedAudio:
    """Decode a stereo or mono audio file to float64 2-channel stereo PCM.

    - Supports WAV, FLAC, AIFF, OGG (Vorbis/Opus), MP3 natively via soundfile.
    - Falls back to external LGPL ffmpeg subprocess only for M4A/AAC when present.
    - Upmixes mono to dual-mono stereo; rejects >2 channels.
    - Preserves native sample rates >= 44.1 kHz; resamples < 44.1 kHz to 48 kHz.
    """
    src = Path(path)
    if not src.exists() or src.stat().st_size == 0:
        raise AudioValidationError(f"Audio file is missing or empty: {src}")

    suffix = src.suffix.lower()
    try:
        data, sr = sf.read(src, dtype="float64", always_2d=True)
        sr = int(sr)
    except (sf.LibsndfileError, RuntimeError) as exc:
        if suffix in FFMPEG_FALLBACK_SUFFIXES:
            data, sr = _decode_via_ffmpeg_fallback(src)
        else:
            raise AudioValidationError(f"Unable to decode '{src.name}': {exc}") from exc

    if data.size == 0:
        raise AudioValidationError(f"Audio file contains zero samples: {src.name}")

    orig_channels = int(data.shape[1])
    if orig_channels > 2:
        raise AudioValidationError(
            f"Only mono or 2-channel stereo audio is supported (got {orig_channels} channels)."
        )
    if orig_channels == 1:
        data = np.repeat(data, 2, axis=1)

    orig_sr = sr
    if sr < MIN_STANDARD_SR:
        data = soxr.resample(data, sr, DEFAULT_RESAMPLE_SR, quality="HQ").astype(
            np.float64, copy=False
        )
        sr = DEFAULT_RESAMPLE_SR

    if not np.all(np.isfinite(data)):
        raise AudioValidationError(f"Decoded audio contains NaN or Inf samples: {src.name}")

    return DecodedAudio(
        audio=np.ascontiguousarray(data, dtype=np.float64),
        sample_rate=sr,
        original_sample_rate=orig_sr,
        original_channels=orig_channels,
    )


def encode_audio(
    audio: np.ndarray,
    sample_rate: int,
    dest: Path | str,
    export_format: ExportFormat = ExportFormat.WAV_24,
) -> Path:
    """Encode 2-channel stereo float audio to a patent-unencumbered format."""
    if audio.ndim != 2 or audio.shape[1] != 2:
        raise AudioValidationError(
            f"Expected 2-channel stereo array (N, 2), got shape {audio.shape}."
        )
    out_path = Path(dest)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if export_format == ExportFormat.WAV_24:
        sf.write(out_path, audio, sample_rate, format="WAV", subtype="PCM_24")
    elif export_format == ExportFormat.WAV_16:
        sf.write(out_path, audio, sample_rate, format="WAV", subtype="PCM_16")
    elif export_format == ExportFormat.FLAC_24:
        sf.write(out_path, audio, sample_rate, format="FLAC", subtype="PCM_24")
    elif export_format == ExportFormat.OGG_OPUS:
        # Opus natively requires 48 kHz (or 8/12/16/24 kHz); resample cleanly if needed.
        write_audio = audio
        write_sr = sample_rate
        if sample_rate != 48000:
            write_audio = soxr.resample(audio, sample_rate, 48000, quality="HQ")
            write_sr = 48000
        sf.write(out_path, write_audio, write_sr, format="OGG", subtype="OPUS")
    else:
        raise AudioValidationError(f"Unsupported export format: {export_format}")

    return out_path
