"""End-to-end smoke test for the local launcher CLI, built SPA mount, and full mastering flow."""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from mastering.api import create_app
from mastering.cli import build_parser


def _write_45s_stereo_mix(path: Path, sr: int = 48000) -> int:
    rng = np.random.default_rng(99)
    n = sr * 45
    t = np.arange(n, dtype=np.float64) / sr
    env = np.where((t >= 10.0) & (t <= 40.0), 0.35, 0.08)
    left = (0.5 * np.sin(2.0 * np.pi * 165.0 * t) + 0.15 * rng.standard_normal(n)) * env
    right = (0.5 * np.sin(2.0 * np.pi * 220.0 * t) + 0.15 * rng.standard_normal(n)) * env
    audio = np.column_stack([left, right])
    sf.write(path, audio, sr, subtype="PCM_24")
    return n


def test_cli_parser_defaults_and_flags() -> None:
    parser = build_parser()
    args = parser.parse_args([])
    assert args.host == "127.0.0.1"
    assert args.port == 8000
    assert args.data_dir == Path("data")
    assert args.open is False

    custom = parser.parse_args(["--host", "0.0.0.0", "--port", "9001", "--data-dir", "tmp_data", "--open"])
    assert custom.host == "0.0.0.0"
    assert custom.port == 9001
    assert custom.data_dir == Path("tmp_data")
    assert custom.open is True


def test_e2e_smoke_spa_upload_preview_tweak_export_qa_and_delete(tmp_path: Path) -> None:
    sr = 48000
    wav_path = tmp_path / "song_45s.wav"
    expected_samples = _write_45s_stereo_mix(wav_path, sr=sr)

    app = create_app(data_dir=tmp_path / "e2e_data", max_workers=1)
    with TestClient(app) as client:
        # Built SPA bundle (frontend/dist) should be auto-served at /
        dist_index = Path(__file__).resolve().parents[1] / "frontend" / "dist" / "index.html"
        if dist_index.exists():
            root_resp = client.get("/")
            assert root_resp.status_code == 200
            assert "Stereo Mastering Studio" in root_resp.text

        # 1. Upload 45s stereo WAV -> verify 30s Preview Segment & A/B buffers
        with wav_path.open("rb") as fh:
            created = client.post("/api/jobs", files={"file": ("song_45s.wav", fh, "audio/wav")})
        assert created.status_code == 201
        job = created.json()
        job_id = job["id"]
        assert job["preview"]["duration_sec"] == 30.0
        assert client.get(job["preview"]["original_url"]).status_code == 200
        assert client.get(job["preview"]["mastered_url"]).status_code == 200

        # 2. Intensity (85%) + Stereo-Image ON + Apple Music (-16 LUFS) preview update
        updated = client.post(
            f"/api/jobs/{job_id}/preview",
            json={
                "profile_id": "balanced",
                "intensity": 0.85,
                "stereo_enhance": True,
                "target_lufs": -16.0,
                "target_dbtp": -1.0,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["controls"]["target_lufs"] == -16.0

        # 3. Trigger full-track 24-bit WAV export and poll until completed
        queued = client.post(f"/api/jobs/{job_id}/export", json={"export_format": "wav24"})
        assert queued.status_code == 202

        deadline = time.monotonic() + 45.0
        polled = None
        while time.monotonic() < deadline:
            polled = client.get(f"/api/jobs/{job_id}").json()
            if polled["status"] in ("completed", "failed"):
                break
            time.sleep(0.25)

        assert polled is not None
        assert polled["status"] == "completed", f"Smoke export failed: {polled}"
        qa = polled["qa_report"]
        assert qa["passed"] is True
        assert abs(qa["measured_lufs"] - (-16.0)) <= 0.5
        assert qa["measured_dbtp"] <= -1.0 + 0.05
        assert qa["samples"] == expected_samples

        # 4. Download exported file & delete job cleanly
        dl = client.get(polled["export_url"])
        assert dl.status_code == 200 and len(dl.content) > 44
        assert client.delete(f"/api/jobs/{job_id}").status_code == 200
        assert client.get(f"/api/jobs/{job_id}").status_code == 404
