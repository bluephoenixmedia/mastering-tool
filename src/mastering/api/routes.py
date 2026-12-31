"""REST API routes for Mastering Jobs, Preview Segments, Reference Profiles, and Exports."""

from __future__ import annotations

import math
import tempfile
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import pyloudnorm as pyln
from fastapi import APIRouter, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from mastering.engine.dsp import eq_chain_response_db
from mastering.engine import (
    EQBand,
    MasteringControls,
    MasteringPlan,
    PlatformTarget,
    analyze,
    get_platform_target,
    list_platform_targets,
    render,
)
from mastering.io import AudioValidationError, ExportFormat, decode_audio, encode_audio
from mastering.preview import select_preview_segment
from mastering.profiles import (
    THIRD_OCTAVE_FREQS,
    ReferenceProfile,
    extract_reference_profile,
    get_builtin_profile,
    list_builtin_profiles,
)
from mastering.storage import JobRecord, JobStatus, JobStore
from mastering.worker.pool import ExportWorkerPool, export_filename_for


class PreviewRequest(BaseModel):
    profile_id: str = "balanced"
    intensity: float = Field(default=0.7, ge=0.0, le=1.0)
    stereo_enhance: bool = False
    profile_enabled: bool = True
    target_enabled: bool = True
    target_lufs: float = Field(default=-14.0, ge=-20.0, le=-8.0)
    target_dbtp: float | None = None
    start_sec: float | None = Field(default=None, ge=0.0)


class ExportRequest(BaseModel):
    export_format: ExportFormat = ExportFormat.WAV_24


def _safe_lufs(audio: np.ndarray, sample_rate: int) -> float | None:
    val = float(pyln.Meter(sample_rate).integrated_loudness(audio))
    return round(val, 2) if math.isfinite(val) else None


def _waveform_peaks(audio: np.ndarray, num_bins: int = 200) -> list[float]:
    mono = 0.5 * (np.abs(audio[:, 0]) + np.abs(audio[:, 1]))
    if len(mono) == 0:
        return []
    bins = np.array_split(mono, min(num_bins, len(mono)))
    return [round(float(np.max(b)), 4) for b in bins]


def _build_analysis_payload(
    plan: MasteringPlan,
    controls: MasteringControls,
    sample_rate: int,
    original_lufs: float | None,
    mastered_lufs: float | None,
) -> dict[str, Any]:
    alpha = float(np.clip(controls.intensity, 0.0, 1.0))
    freqs_arr = np.array(THIRD_OCTAVE_FREQS, dtype=np.float64)
    if controls.profile_enabled and alpha > 0.0:
        applied_bands = [
            EQBand(b.kind, b.freq_hz, b.q, alpha * b.gain_db) for b in plan.eq_bands
        ]
        eq_curve = eq_chain_response_db(applied_bands, freqs_arr, sample_rate)
        eff_comp_ratio = round(1.0 + alpha * (plan.comp_ratio - 1.0), 2)
        eff_warmth = round(alpha * plan.warmth_drive, 3)
    else:
        applied_bands = [EQBand(b.kind, b.freq_hz, b.q, 0.0) for b in plan.eq_bands]
        eq_curve = np.zeros_like(freqs_arr)
        eff_comp_ratio = 1.0
        eff_warmth = 0.0

    eff_side_delta = (
        round(alpha * plan.side_gain_delta_db, 2)
        if (controls.target_enabled and controls.stereo_enhance and alpha > 0.0)
        else 0.0
    )
    lufs_delta = (
        round(mastered_lufs - original_lufs, 2)
        if (original_lufs is not None and mastered_lufs is not None)
        else None
    )

    return {
        "freqs_hz": list(THIRD_OCTAVE_FREQS),
        "input_spectrum_db": list(plan.input_spectrum_db),
        "reference_spectrum_db": list(plan.reference_spectrum_db),
        "eq_curve_db": [round(float(v), 2) for v in eq_curve],
        "eq_bands": [
            {"freq_hz": b.freq_hz, "kind": b.kind, "applied_gain_db": round(b.gain_db, 2)}
            for b in applied_bands
        ],
        "metrics": {
            "input_lufs": round(plan.input_lufs, 2) if plan.input_lufs is not None else original_lufs,
            "output_lufs": mastered_lufs,
            "lufs_delta": lufs_delta,
            "input_crest_db": round(plan.input_crest_db, 2),
            "comp_ratio": eff_comp_ratio,
            "warmth_drive": eff_warmth,
            "input_correlation": round(plan.input_correlation, 2),
            "side_gain_delta_db": eff_side_delta,
        },
    }


def _serialize_job(
    job: JobRecord,
    *,
    original_lufs: float | None = None,
    mastered_lufs: float | None = None,
    waveform: list[float] | None = None,
    analysis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = job.to_dict()
    payload["preview"] = {
        "start_sec": job.preview_start_sec,
        "duration_sec": min(30.0, job.duration_sec),
        "original_url": f"/api/jobs/{job.id}/audio/preview_original",
        "mastered_url": f"/api/jobs/{job.id}/audio/preview_mastered",
        "original_lufs": original_lufs,
        "mastered_lufs": mastered_lufs,
    }
    payload["export_url"] = (
        f"/api/jobs/{job.id}/audio/export"
        if job.status == JobStatus.COMPLETED and job.export_format
        else None
    )
    if waveform is not None:
        payload["waveform"] = waveform
    if analysis is not None:
        payload["analysis"] = analysis
    return payload


def _require_input_file(store: JobStore, job_id: str) -> Path:
    path = store.find_input(job_id)
    if path is None:
        raise HTTPException(status_code=404, detail="Input audio file not found for job")
    return path


def _load_profile(store: JobStore, job_id: str, profile_id: str) -> ReferenceProfile:
    if profile_id == "custom":
        ref_path = store.find_reference(job_id)
        if ref_path is None:
            raise HTTPException(status_code=400, detail="No custom reference uploaded for this job")
        decoded_ref = decode_audio(ref_path)
        return extract_reference_profile(decoded_ref.audio, decoded_ref.sample_rate)
    try:
        return get_builtin_profile(profile_id)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def build_router() -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/profiles")
    def get_profiles() -> dict[str, Any]:
        return {
            "profiles": [p.to_dict() for p in list_builtin_profiles()],
            "targets": [t.to_dict() for t in list_platform_targets()],
        }

    @router.get("/jobs")
    def list_jobs(request: Request) -> dict[str, Any]:
        store: JobStore = request.app.state.store
        return {"jobs": [_serialize_job(j) for j in store.list_jobs()]}

    @router.post("/jobs", status_code=status.HTTP_201_CREATED)
    async def create_job(
        request: Request,
        file: UploadFile = File(...),
        reference: UploadFile | None = File(default=None),
    ) -> dict[str, Any]:
        store: JobStore = request.app.state.store
        raw_name = Path(file.filename or "upload.wav").name
        suffix = Path(raw_name).suffix.lower() or ".wav"
        job_id = uuid.uuid4().hex[:12]

        try:
            input_path = store.save_input_bytes(job_id, suffix, await file.read())
            decoded = decode_audio(input_path)

            if reference is not None:
                ref_suffix = Path(reference.filename or "ref.wav").suffix.lower() or ".wav"
                ref_path = store.save_reference_bytes(job_id, ref_suffix, await reference.read())
                decoded_ref = decode_audio(ref_path)
                profile = extract_reference_profile(decoded_ref.audio, decoded_ref.sample_rate)
                profile_id = "custom"
            else:
                profile = get_builtin_profile("balanced")
                profile_id = "balanced"
        except AudioValidationError as exc:
            store.remove_job_dir(job_id)
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        default_target = get_platform_target("spotify")
        controls_dict: dict[str, Any] = {
            "intensity": 0.7,
            "stereo_enhance": False,
            "profile_enabled": True,
            "target_enabled": True,
            "target_lufs": default_target.target_lufs,
            "target_dbtp": default_target.target_dbtp,
        }

        segment = select_preview_segment(decoded.audio, decoded.sample_rate, duration_sec=30.0)
        plan = analyze(decoded.audio, decoded.sample_rate, profile)

        job = store.create_job(
            job_id=job_id,
            filename=raw_name,
            sample_rate=decoded.sample_rate,
            duration_sec=decoded.duration_sec,
            preview_start_sec=segment.start_sec,
            profile_id=profile_id,
            controls=controls_dict,
        )
        store.save_plan(job.id, plan.to_dict())

        encode_audio(
            segment.audio,
            decoded.sample_rate,
            store.artifact_path(job.id, "preview_original.wav"),
            ExportFormat.WAV_24,
        )
        rendered = render(
            segment.audio,
            decoded.sample_rate,
            plan,
            MasteringControls(intensity=0.7, stereo_enhance=False),
            default_target,
        )
        encode_audio(
            rendered.audio,
            decoded.sample_rate,
            store.artifact_path(job.id, "preview_mastered.wav"),
            ExportFormat.WAV_24,
        )

        orig_lufs = _safe_lufs(segment.audio, decoded.sample_rate)
        mast_lufs = round(rendered.output_lufs, 2) if math.isfinite(rendered.output_lufs) else None
        init_controls = MasteringControls(intensity=0.7, stereo_enhance=False)
        return _serialize_job(
            job,
            original_lufs=orig_lufs,
            mastered_lufs=mast_lufs,
            waveform=_waveform_peaks(decoded.audio),
            analysis=_build_analysis_payload(plan, init_controls, decoded.sample_rate, orig_lufs, mast_lufs),
        )

    @router.post("/jobs/{job_id}/reference")
    async def upload_custom_reference(
        request: Request,
        job_id: str,
        reference: UploadFile = File(...),
    ) -> dict[str, Any]:
        store: JobStore = request.app.state.store
        job = store.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Mastering Job not found")

        ref_suffix = Path(reference.filename or "ref.wav").suffix.lower() or ".wav"
        ref_bytes = await reference.read()

        # Validate replacement in a temp file before overwriting any existing reference
        try:
            with tempfile.TemporaryDirectory(prefix="mastering_ref_") as tmp_dir:
                tmp_ref = Path(tmp_dir) / f"reference{ref_suffix}"
                tmp_ref.write_bytes(ref_bytes)
                decoded_ref = decode_audio(tmp_ref)
                profile = extract_reference_profile(decoded_ref.audio, decoded_ref.sample_rate)
        except AudioValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        store.save_reference_bytes(job_id, ref_suffix, ref_bytes)
        decoded = decode_audio(_require_input_file(store, job_id))
        plan = analyze(decoded.audio, decoded.sample_rate, profile)
        store.save_plan(job_id, plan.to_dict())

        segment = select_preview_segment(
            decoded.audio, decoded.sample_rate, duration_sec=30.0, start_sec=job.preview_start_sec
        )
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
        rendered = render(segment.audio, decoded.sample_rate, plan, controls, target)
        encode_audio(
            rendered.audio,
            decoded.sample_rate,
            store.artifact_path(job_id, "preview_mastered.wav"),
            ExportFormat.WAV_24,
        )

        updated = store.update_job(job_id, profile_id="custom")
        orig_lufs = _safe_lufs(segment.audio, decoded.sample_rate)
        mast_lufs = round(rendered.output_lufs, 2) if math.isfinite(rendered.output_lufs) else None
        return _serialize_job(
            updated,
            original_lufs=orig_lufs,
            mastered_lufs=mast_lufs,
            analysis=_build_analysis_payload(plan, controls, decoded.sample_rate, orig_lufs, mast_lufs),
        )

    @router.post("/jobs/{job_id}/preview")
    def update_preview(
        request: Request,
        job_id: str,
        body: PreviewRequest,
    ) -> dict[str, Any]:
        store: JobStore = request.app.state.store
        job = store.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Mastering Job not found")

        decoded = decode_audio(_require_input_file(store, job_id))

        if body.profile_id != job.profile_id:
            profile = _load_profile(store, job_id, body.profile_id)
            plan = analyze(decoded.audio, decoded.sample_rate, profile)
            store.save_plan(job_id, plan.to_dict())
        else:
            plan = MasteringPlan.from_dict(store.load_plan(job_id))

        start_sec = body.start_sec if body.start_sec is not None else job.preview_start_sec
        segment = select_preview_segment(
            decoded.audio, decoded.sample_rate, duration_sec=30.0, start_sec=start_sec
        )
        if body.start_sec is not None:
            encode_audio(
                segment.audio,
                decoded.sample_rate,
                store.artifact_path(job_id, "preview_original.wav"),
                ExportFormat.WAV_24,
            )

        target = PlatformTarget.custom(
            target_lufs=body.target_lufs,
            target_dbtp=body.target_dbtp,
        )
        controls = MasteringControls(
            intensity=body.intensity,
            stereo_enhance=body.stereo_enhance,
            profile_enabled=body.profile_enabled,
            target_enabled=body.target_enabled,
        )
        rendered = render(segment.audio, decoded.sample_rate, plan, controls, target)
        encode_audio(
            rendered.audio,
            decoded.sample_rate,
            store.artifact_path(job_id, "preview_mastered.wav"),
            ExportFormat.WAV_24,
        )

        updated = store.update_job(
            job_id,
            preview_start_sec=segment.start_sec,
            profile_id=body.profile_id,
            controls={
                "intensity": controls.intensity,
                "stereo_enhance": controls.stereo_enhance,
                "profile_enabled": controls.profile_enabled,
                "target_enabled": controls.target_enabled,
                "target_lufs": target.target_lufs,
                "target_dbtp": target.target_dbtp,
            },
        )
        orig_lufs = _safe_lufs(segment.audio, decoded.sample_rate)
        mast_lufs = round(rendered.output_lufs, 2) if math.isfinite(rendered.output_lufs) else None
        return _serialize_job(
            updated,
            original_lufs=orig_lufs,
            mastered_lufs=mast_lufs,
            analysis=_build_analysis_payload(plan, controls, decoded.sample_rate, orig_lufs, mast_lufs),
        )

    @router.post("/jobs/{job_id}/export", status_code=status.HTTP_202_ACCEPTED)
    def enqueue_export(
        request: Request,
        job_id: str,
        body: ExportRequest,
    ) -> dict[str, Any]:
        store: JobStore = request.app.state.store
        pool: ExportWorkerPool = request.app.state.worker_pool
        job = store.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Mastering Job not found")

        updated = store.update_job(
            job_id,
            status=JobStatus.QUEUED,
            export_format=body.export_format.value,
            clear_error=True,
            clear_qa_report=True,
        )
        pool.submit_export(job_id, body.export_format)
        return _serialize_job(updated)

    @router.get("/jobs/{job_id}")
    def get_job(request: Request, job_id: str) -> dict[str, Any]:
        store: JobStore = request.app.state.store
        job = store.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Mastering Job not found")
        analysis = None
        plan_path = store.artifact_path(job_id, "plan.json")
        if plan_path.exists():
            plan = MasteringPlan.from_dict(store.load_plan(job_id))
            controls = MasteringControls(
                intensity=float(job.controls.get("intensity", 0.7)),
                stereo_enhance=bool(job.controls.get("stereo_enhance", False)),
                profile_enabled=bool(job.controls.get("profile_enabled", True)),
                target_enabled=bool(job.controls.get("target_enabled", True)),
            )
            analysis = _build_analysis_payload(plan, controls, job.sample_rate, plan.input_lufs, None)
        return _serialize_job(job, analysis=analysis)

    @router.get("/jobs/{job_id}/audio/{artifact}")
    def get_job_audio(request: Request, job_id: str, artifact: str) -> FileResponse:
        store: JobStore = request.app.state.store
        job = store.get_job(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Mastering Job not found")

        if artifact == "preview_original":
            path = store.artifact_path(job_id, "preview_original.wav")
            media_type = "audio/wav"
        elif artifact == "preview_mastered":
            path = store.artifact_path(job_id, "preview_mastered.wav")
            media_type = "audio/wav"
        elif artifact == "export":
            if job.status != JobStatus.COMPLETED or not job.export_format:
                raise HTTPException(status_code=409, detail="Verified export is not ready")
            fmt = ExportFormat(job.export_format)
            path = store.artifact_path(job_id, export_filename_for(fmt))
            media_type = {
                ExportFormat.WAV_24: "audio/wav",
                ExportFormat.WAV_16: "audio/wav",
                ExportFormat.FLAC_24: "audio/flac",
                ExportFormat.OGG_OPUS: "audio/ogg",
            }[fmt]
        else:
            raise HTTPException(status_code=404, detail=f"Unknown audio artifact: '{artifact}'")

        if not path.exists():
            raise HTTPException(status_code=404, detail="Audio artifact file missing on disk")
        return FileResponse(path, media_type=media_type, filename=path.name)

    @router.delete("/jobs/{job_id}")
    def delete_job(request: Request, job_id: str) -> dict[str, Any]:
        store: JobStore = request.app.state.store
        if not store.delete_job(job_id):
            raise HTTPException(status_code=404, detail="Mastering Job not found")
        return {"deleted": True, "id": job_id}

    return router
