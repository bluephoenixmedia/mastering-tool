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


def test_full_api_lifecycle_upload_preview_export_qa_and_delete(tmp_path: Path, monkeypatch) -> None:
    import time
    from fastapi.testclient import TestClient
    from mastering.api import create_app
    import mastering.api.routes as routes_mod

    app = create_app(data_dir=tmp_path / "api_data", max_workers=1)
    wav_path = _write_test_wav(tmp_path / "track.wav", sr=48000, seconds=4.0, channels=2)

    with TestClient(app) as client:
        # 1. List profiles & targets
        prof_resp = client.get("/api/profiles")
        assert prof_resp.status_code == 200
        body = prof_resp.json()
        assert [p["id"] for p in body["profiles"]] == [
            "balanced",
            "warm",
            "punchy",
            "bright",
            "club_bass",
            "vocal_focus",
            "vintage_tape",
            "acoustic_open",
        ]
        assert [t["id"] for t in body["targets"]] == ["spotify", "apple_music", "club"]

        # 2. Reject >2-channel upload with HTTP 400
        surround_path = _write_test_wav(tmp_path / "surround.wav", sr=48000, seconds=1.0, channels=6)
        with surround_path.open("rb") as fh:
            bad = client.post("/api/jobs", files={"file": ("surround.wav", fh, "audio/wav")})
        assert bad.status_code == 400

        # 3. Upload valid stereo track
        with wav_path.open("rb") as fh:
            created = client.post("/api/jobs", files={"file": ("track.wav", fh, "audio/wav")})
        assert created.status_code == 201
        job = created.json()
        job_id = job["id"]
        assert job["status"] == "ready"
        assert len(job["analysis"]["freqs_hz"]) == 28
        assert len(job["analysis"]["input_spectrum_db"]) == 28
        assert len(job["analysis"]["reference_spectrum_db"]) == 28
        assert len(job["analysis"]["eq_curve_db"]) == 28
        assert len(job["analysis"]["eq_bands"]) == 6
        assert job["preview"]["original_url"].endswith("/audio/preview_original")
        assert job["preview"]["mastered_url"].endswith("/audio/preview_mastered")

        # Stream original & mastered preview buffers
        orig_audio = client.get(job["preview"]["original_url"])
        mast_audio = client.get(job["preview"]["mastered_url"])
        assert orig_audio.status_code == 200 and len(orig_audio.content) > 44
        assert mast_audio.status_code == 200 and len(mast_audio.content) > 44

        # 4. Preview tweak reuses cached MasteringPlan (must NOT re-run analyze) and enforces -2 dBTP > -14 LUFS
        analyze_calls = {"n": 0}
        real_analyze = routes_mod.analyze

        def spy_analyze(*args, **kwargs):
            analyze_calls["n"] += 1
            return real_analyze(*args, **kwargs)

        monkeypatch.setattr(routes_mod, "analyze", spy_analyze)
        prev_resp = client.post(
            f"/api/jobs/{job_id}/preview",
            json={
                "profile_id": "balanced",
                "intensity": 0.85,
                "stereo_enhance": True,
                "target_lufs": -12.0,
                "start_sec": 0.5,
            },
        )
        assert prev_resp.status_code == 200
        assert analyze_calls["n"] == 0
        prev_body = prev_resp.json()
        assert prev_body["controls"]["target_lufs"] == -12.0
        assert prev_body["controls"]["target_dbtp"] == -2.0

        # 5. Enqueue full-track async export and poll until completed
        exp_resp = client.post(
            f"/api/jobs/{job_id}/export",
            json={"export_format": "wav24"},
        )
        assert exp_resp.status_code == 202

        deadline = time.monotonic() + 25.0
        polled = None
        while time.monotonic() < deadline:
            polled = client.get(f"/api/jobs/{job_id}").json()
            if polled["status"] in ("completed", "failed"):
                break
            time.sleep(0.15)
        assert polled is not None
        assert polled["status"] == "completed", f"Export failed: {polled}"
        assert polled["qa_report"]["passed"] is True
        assert (tmp_path / "api_data" / "jobs" / job_id / "qa_report.json").exists()
        assert polled["export_url"].endswith("/audio/export")

        # 6. Download verified 24-bit WAV
        dl = client.get(polled["export_url"])
        assert dl.status_code == 200 and len(dl.content) > 44

        # 7. List jobs & delete job cleanly
        listed = client.get("/api/jobs").json()
        assert len(listed["jobs"]) == 1
        del_resp = client.delete(f"/api/jobs/{job_id}")
        assert del_resp.status_code == 200
        assert client.get(f"/api/jobs/{job_id}").status_code == 404
        assert not (tmp_path / "api_data" / "jobs" / job_id).exists()

