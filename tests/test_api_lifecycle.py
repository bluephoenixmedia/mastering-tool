"""Seam tests for SQLite job store, local artifact storage, async worker, and FastAPI lifecycle."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf

from mastering.storage import JobRecord, JobStatus, JobStore


def _write_test_wav(path: Path, sr: int = 48000, seconds: float = 4.0, channels: int = 2) -> Path:
    rng = np.random.default_rng(42)
    n = int(sr * seconds)
    t = np.arange(n, dtype=np.float64) / sr
    base = 0.2 * np.sin(2.0 * np.pi * 220.0 * t) + 0.05 * rng.standard_normal(n)
    audio = np.column_stack([base for _ in range(channels)])
    sf.write(path, audio, sr, subtype="PCM_24")
    return path


def test_job_store_persists_lists_updates_and_deletes_job_and_folder(tmp_path: Path) -> None:
    store = JobStore(tmp_path / "data")

    created = store.create_job(
        filename="demo.wav",
        sample_rate=48000,
        duration_sec=4.0,
        preview_start_sec=0.0,
        profile_id="balanced",
        controls={"intensity": 0.7, "stereo_enhance": False, "target_lufs": -14.0, "target_dbtp": -1.0},
    )
    assert isinstance(created, JobRecord)
    assert created.status == JobStatus.READY
    assert store.job_dir(created.id).is_dir()

    # Write a dummy artifact inside the job folder to verify cleanup on delete
    artifact = store.job_dir(created.id) / "input.wav"
    artifact.write_bytes(b"abc")

    updated = store.update_job(
        created.id,
        status=JobStatus.COMPLETED,
        export_format="wav24",
        qa_report={"passed": True},
    )
    assert updated.status == JobStatus.COMPLETED
    assert updated.qa_report == {"passed": True}

    listed = store.list_jobs()
    assert len(listed) == 1
    assert listed[0].id == created.id

    assert store.delete_job(created.id) is True
    assert store.get_job(created.id) is None
    assert not store.job_dir(created.id).exists()
