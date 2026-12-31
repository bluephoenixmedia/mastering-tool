"""Post-render QA Gate: re-reads rendered audio from disk and enforces delivery invariants."""

from __future__ import annotations

import dataclasses
import enum
import math
from pathlib import Path
from typing import Any

import numpy as np
import pyloudnorm as pyln
import soundfile as sf

from mastering.engine import (
    MasteringControls,
    MasteringPlan,
    PlatformTarget,
    measure_true_peak_dbtp,
    render,
)
from mastering.io import ExportFormat, encode_audio

_LOSSLESS_FORMATS = frozenset({ExportFormat.WAV_24, ExportFormat.WAV_16, ExportFormat.FLAC_24})


class QAFailureCode(str, enum.Enum):
    EMPTY_OR_MISSING = "empty_or_missing"
    UNREADABLE_CONTAINER = "unreadable_container"
    CHANNEL_MISMATCH = "channel_mismatch"
    SAMPLE_RATE_MISMATCH = "sample_rate_mismatch"
    DURATION_MISMATCH = "duration_mismatch"
    NAN_OR_INF = "nan_or_inf"
    TRUE_PEAK_CLIPPING = "true_peak_clipping"
    TRUE_PEAK_OVERSHOOT = "true_peak_overshoot"
    LUFS_OUT_OF_TOLERANCE = "lufs_out_of_tolerance"


_RETRYABLE_CODES = frozenset({
    QAFailureCode.TRUE_PEAK_OVERSHOOT,
    QAFailureCode.LUFS_OUT_OF_TOLERANCE,
})


@dataclasses.dataclass(frozen=True)
class QAReport:
    """Structured result of the mandatory post-render QA Gate."""

    passed: bool
    file_bytes: int
    sample_rate: int
    channels: int
    samples: int
    measured_lufs: float | None
    measured_dbtp: float | None
    has_nan_inf: bool
    warnings: tuple[str, ...]
    failures: tuple[str, ...]
    failure_codes: tuple[QAFailureCode, ...] = ()
    attempts: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "file_bytes": self.file_bytes,
            "sample_rate": self.sample_rate,
            "channels": self.channels,
            "samples": self.samples,
            "measured_lufs": self.measured_lufs,
            "measured_dbtp": self.measured_dbtp,
            "has_nan_inf": self.has_nan_inf,
            "warnings": list(self.warnings),
            "failures": list(self.failures),
            "failure_codes": [c.value for c in self.failure_codes],
            "attempts": self.attempts,
        }


def run_qa_gate(
    output_path: Path | str,
    expected_samples: int,
    expected_sample_rate: int,
    export_format: ExportFormat,
    platform_target: PlatformTarget,
    attempts: int = 1,
    enforce_target: bool = True,
) -> QAReport:
    """Re-read rendered file from disk and enforce all 4 QA Gate invariants."""
    path = Path(output_path)
    if not path.exists() or path.stat().st_size == 0:
        return QAReport(
            passed=False,
            file_bytes=0,
            sample_rate=0,
            channels=0,
            samples=0,
            measured_lufs=None,
            measured_dbtp=None,
            has_nan_inf=False,
            warnings=(),
            failures=("output file is missing or empty",),
            failure_codes=(QAFailureCode.EMPTY_OR_MISSING,),
            attempts=attempts,
        )

    file_bytes = path.stat().st_size
    try:
        data, sr = sf.read(path, dtype="float64", always_2d=True)
        sr = int(sr)
    except (sf.LibsndfileError, RuntimeError) as exc:
        return QAReport(
            passed=False,
            file_bytes=file_bytes,
            sample_rate=0,
            channels=0,
            samples=0,
            measured_lufs=None,
            measured_dbtp=None,
            has_nan_inf=False,
            warnings=(),
            failures=(f"unreadable container header: {exc}",),
            failure_codes=(QAFailureCode.UNREADABLE_CONTAINER,),
            attempts=attempts,
        )

    samples, channels = int(data.shape[0]), int(data.shape[1])
    failures: list[str] = []
    codes: list[QAFailureCode] = []
    warnings: list[str] = []

    if channels != 2:
        failures.append(f"expected 2 stereo channels, got {channels}")
        codes.append(QAFailureCode.CHANNEL_MISMATCH)

    expected_sr = 48000 if export_format == ExportFormat.OGG_OPUS else expected_sample_rate
    if sr != expected_sr:
        failures.append(f"sample_rate mismatch: expected {expected_sr}, got {sr}")
        codes.append(QAFailureCode.SAMPLE_RATE_MISMATCH)

    if export_format in _LOSSLESS_FORMATS:
        if samples != expected_samples:
            failures.append(f"sample count mismatch: expected {expected_samples}, got {samples}")
            codes.append(QAFailureCode.DURATION_MISMATCH)
    else:
        expected_dur = expected_samples / float(expected_sample_rate)
        actual_dur = samples / float(max(sr, 1))
        if abs(actual_dur - expected_dur) > 0.1:
            failures.append(
                f"duration mismatch: expected {expected_dur:.3f}s, got {actual_dur:.3f}s"
            )
            codes.append(QAFailureCode.DURATION_MISMATCH)

    has_nan_inf = bool(not np.all(np.isfinite(data)))
    if has_nan_inf:
        failures.append("rendered audio contains NaN or Inf samples")
        codes.append(QAFailureCode.NAN_OR_INF)

    measured_dbtp: float | None = None
    measured_lufs: float | None = None
    if not has_nan_inf and samples > 0 and channels == 2:
        measured_dbtp = round(measure_true_peak_dbtp(data, sr, quality="MQ"), 3)
        if measured_dbtp > 0.0:
            failures.append(f"true_peak clipping detected: {measured_dbtp:.2f} dBTP > 0.0 dBFS")
            codes.append(QAFailureCode.TRUE_PEAK_CLIPPING)
        elif enforce_target and measured_dbtp > platform_target.target_dbtp + 0.05:
            failures.append(
                f"true_peak overshoot: {measured_dbtp:.2f} dBTP > {platform_target.target_dbtp:.2f} dBTP"
            )
            codes.append(QAFailureCode.TRUE_PEAK_OVERSHOOT)

        raw_lufs = float(pyln.Meter(sr).integrated_loudness(data))
        if not math.isfinite(raw_lufs) or raw_lufs < -65.0:
            warnings.append("near-silent input below BS.1770 gating threshold; skipped LUFS check")
            measured_lufs = None
        else:
            measured_lufs = round(raw_lufs, 3)
            if enforce_target and abs(raw_lufs - platform_target.target_lufs) > 0.5:
                failures.append(
                    f"lufs out of tolerance: {raw_lufs:.2f} LUFS vs target {platform_target.target_lufs:.2f} LUFS"
                )
                codes.append(QAFailureCode.LUFS_OUT_OF_TOLERANCE)

    return QAReport(
        passed=len(failures) == 0,
        file_bytes=file_bytes,
        sample_rate=sr,
        channels=channels,
        samples=samples,
        measured_lufs=measured_lufs,
        measured_dbtp=measured_dbtp,
        has_nan_inf=has_nan_inf,
        warnings=tuple(warnings),
        failures=tuple(failures),
        failure_codes=tuple(codes),
        attempts=attempts,
    )


def render_and_verify(
    audio: np.ndarray,
    sample_rate: int,
    plan: MasteringPlan,
    controls: MasteringControls,
    platform_target: PlatformTarget,
    dest: Path | str,
    export_format: ExportFormat = ExportFormat.WAV_24,
) -> QAReport:
    """Render, encode, and enforce QA Gate with 1 conservative retry on marginal overshoot."""
    out_path = Path(dest)
    expected_samples = len(audio)

    rendered = render(audio, sample_rate, plan, controls, platform_target)
    encode_audio(rendered.audio, sample_rate, out_path, export_format)
    report = run_qa_gate(
        out_path,
        expected_samples,
        sample_rate,
        export_format,
        platform_target,
        attempts=1,
        enforce_target=controls.target_enabled,
    )
    if report.passed:
        return report

    code_set = set(report.failure_codes)
    if controls.target_enabled and code_set and code_set.issubset(_RETRYABLE_CODES):
        retry_ceiling = (
            platform_target.target_dbtp - 0.3
            if QAFailureCode.TRUE_PEAK_OVERSHOOT in code_set
            else platform_target.target_dbtp
        )
        retry_controls = (
            MasteringControls(
                intensity=controls.intensity * 0.7,
                stereo_enhance=controls.stereo_enhance,
            )
            if QAFailureCode.LUFS_OUT_OF_TOLERANCE in code_set
            else controls
        )
        conservative_target = PlatformTarget(
            id=platform_target.id,
            name=platform_target.name,
            target_lufs=platform_target.target_lufs,
            target_dbtp=retry_ceiling,
        )
        rendered_retry = render(audio, sample_rate, plan, retry_controls, conservative_target)
        encode_audio(rendered_retry.audio, sample_rate, out_path, export_format)
        report = run_qa_gate(
            out_path, expected_samples, sample_rate, export_format, platform_target, attempts=2
        )
        if report.passed:
            return report

    # Quarantine / delete failed output so corrupt or out-of-spec files are never delivered
    if out_path.exists():
        out_path.unlink()
    return report
