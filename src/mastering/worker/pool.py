"""CPU-isolated ProcessPoolExecutor worker for full-track Mastering Jobs."""

from __future__ import annotations

from concurrent.futures import Future, ProcessPoolExecutor
from pathlib import Path
from typing import Any

from mastering.engine import (
    MasteringControls,
    MasteringPlan,
    PlatformTarget,
)
from mastering.io import ExportFormat, decode_audio
from mastering.qa import render_and_verify
from mastering.storage import JobStatus, JobStore

_FORMAT_EXTENSIONS: dict[ExportFormat, str] = {
    ExportFormat.WAV_24: ".wav",
    ExportFormat.WAV_16: ".wav",
    ExportFormat.FLAC_24: ".flac",
    ExportFormat.OGG_OPUS: ".ogg",
}


def export_filename_for(export_format: ExportFormat) -> str:
    return f"export_{export_format.value}{_FORMAT_EXTENSIONS[export_format]}"


def _process_export_job(
    data_dir_str: str,
    job_id: str,
    export_format_value: str,
) -> dict[str, Any]:
    """Top-level picklable worker function executed in a child process."""
    store = JobStore(Path(data_dir_str))
    job = store.get_job(job_id)
    if job is None:
        return {"error": f"Mastering Job {job_id} not found"}

    store.update_job(
        job_id,
        status=JobStatus.PROCESSING,
        export_format=export_format_value,
        clear_error=True,
    )

    try:
        input_path = store.find_input(job_id)
        if input_path is None:
            raise FileNotFoundError(f"Input audio missing for Mastering Job {job_id}")
        decoded = decode_audio(input_path)
        plan = MasteringPlan.from_dict(store.load_plan(job_id))

        controls = MasteringControls(
            intensity=float(job.controls.get("intensity", 0.7)),
            stereo_enhance=bool(job.controls.get("stereo_enhance", False)),
            profile_enabled=bool(job.controls.get("profile_enabled", True)),
            target_enabled=bool(job.controls.get("target_enabled", True)),
        )
        target = PlatformTarget.custom(
            target_lufs=float(job.controls.get("target_lufs", -14.0)),
            target_dbtp=job.controls.get("target_dbtp"),
        )
        fmt = ExportFormat(export_format_value)
        dest = store.artifact_path(job_id, export_filename_for(fmt))

        report = render_and_verify(
            audio=decoded.audio,
            sample_rate=decoded.sample_rate,
            plan=plan,
            controls=controls,
            platform_target=target,
            dest=dest,
            export_format=fmt,
        )
        report_dict = report.to_dict()
        store.save_qa_report(job_id, report_dict)
        if report.passed:
            store.update_job(
                job_id,
                status=JobStatus.COMPLETED,
                qa_report=report_dict,
                export_format=fmt.value,
                clear_error=True,
            )
        else:
            store.update_job(
                job_id,
                status=JobStatus.FAILED,
                qa_report=report_dict,
                export_format=fmt.value,
                error_message="; ".join(report.failures) or "QA Gate failed",
            )
        return report_dict
    except Exception as exc:  # noqa: BLE001
        store.update_job(
            job_id,
            status=JobStatus.FAILED,
            error_message=str(exc),
        )
        return {"passed": False, "error": str(exc)}


class ExportWorkerPool:
    """Manages a local ProcessPoolExecutor for background full-track exports."""

    def __init__(self, data_dir: Path | str, max_workers: int = 2) -> None:
        self.data_dir = Path(data_dir)
        self._executor = ProcessPoolExecutor(max_workers=max(1, max_workers))
        self._futures: dict[str, Future[dict[str, Any]]] = {}

    def submit_export(self, job_id: str, export_format: ExportFormat) -> Future[dict[str, Any]]:
        fut = self._executor.submit(
            _process_export_job,
            str(self.data_dir),
            job_id,
            export_format.value,
        )
        self._futures[job_id] = fut
        return fut

    def shutdown(self, wait: bool = True) -> None:
        self._executor.shutdown(wait=wait, cancel_futures=False)
