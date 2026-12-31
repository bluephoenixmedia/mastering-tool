# 10 — FastAPI backend, SQLite job store, and async Mastering Job worker

Status: resolved

## Parent

[spec.md](../spec.md)

## Area

- `pyproject.toml` (add `fastapi`, `uvicorn`, `python-multipart`, `httpx` test dep)
- `src/mastering/api/`
- `src/mastering/storage/`
- `src/mastering/worker/`
- `tests/test_api_lifecycle.py`

## What to build

Build the single-machine backend, SQLite persistence, local-disk artifact storage, and `ProcessPoolExecutor` async worker (`ADR-0002`):

1. **Storage & SQLite (`src/mastering/storage/`):**
   - Thin local-disk artifact store rooted at a configurable directory (default `./data/jobs/<job_id>/`) storing input audio, optional custom reference, cached `MasteringPlan` JSON, Original & Mastered 30 s **Preview Segment** WAVs, exported master, and QA report JSON.
   - SQLite **Mastering Job** table tracking `id`, `status` (`ready | queued | processing | completed | failed`), `filename`, `sample_rate`, `duration_sec`, `preview_start_sec`, `profile_id`, `controls_json`, `qa_report_json`, `export_format`, `error_message`, `created_at`, `updated_at`.
2. **Async Worker (`src/mastering/worker/`):**
   - `ProcessPoolExecutor` CPU worker pool executing full-track `render()` + **QA Gate** (with 1 conservative retry and quarantine/delete on final QA failure) without blocking FastAPI's event loop.
3. **REST API (`src/mastering/api/`):**
   - `GET /api/profiles` — list the 4 built-in **Reference Profiles** and **Platform Target** presets.
   - `POST /api/jobs` — multipart upload of input track (and optional custom reference), validate stereo/mono (400 on `>2` channels), auto-select 30 s **Preview Segment**, run `analyze()`, cache `MasteringPlan`, render initial default preview, and return job metadata + Original/Mastered preview URLs & LUFS.
   - `POST /api/jobs/{id}/preview` — accept `{profile_id, intensity, stereo_enhance, target_lufs, target_dbtp, start_sec?}` (plus optional custom reference upload endpoint `POST /api/jobs/{id}/reference`); re-run `analyze()` only if profile/reference changed, otherwise re-run `render()` only on the 30 s **Preview Segment** and return updated preview audio URL + measured LUFS.
   - `POST /api/jobs/{id}/export` — enqueue full-track async **Mastering Job** with chosen export format (`wav24`, `wav16`, `flac24`, `opus`).
   - `GET /api/jobs/{id}` — polling endpoint returning job status, QA report, and download URL.
   - `GET /api/jobs/{id}/audio/{artifact}` — stream Original preview, Mastered preview, or verified export download.
   - `GET /api/jobs` & `DELETE /api/jobs/{id}` — list job history and delete SQLite row + local artifact folder.
   - Serve built frontend static files when present (falling back cleanly to API-only in dev).

## Acceptance criteria

- [ ] `pytest` exercises the full HTTP lifecycle against a temp SQLite DB and temp storage dir: `POST /api/jobs` → `POST /api/jobs/{id}/preview` (intensity & `start_sec` tweak) → `POST /api/jobs/{id}/export` → poll `GET /api/jobs/{id}` to `completed` with QA Gate `passed: true` → download verified 24-bit WAV → `DELETE /api/jobs/{id}` removes DB row and disk folder.
- [ ] Uploading a `>2`-channel file returns HTTP 400 with a clear error message.
- [ ] Tweaking `intensity` or `target_lufs` via `POST /api/jobs/{id}/preview` reuses the cached `MasteringPlan` without re-running `analyze()`.
- [ ] Targeting hotter than `−14.0 LUFS` enforces `−2.0 dBTP` ceiling server-side.

## Blocked by

09

## Trace

`holon: probe slice=#10 result=pass cycles=2 first-pass=yes`
`holon: vet slice=#10 result=rework round=1`
`holon: recurrence ref=term-mastering-job,adr-0002`
`holon: vet slice=#10 result=accepted round=2`
