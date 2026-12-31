---
status: accepted
---

# Single-Machine FastAPI, SQLite, ProcessPoolExecutor & Web Audio A/B Architecture

The local web application runs as a single-machine Python FastAPI server backed by SQLite for Mastering Job state, a `ProcessPoolExecutor` worker pool for CPU-isolated DSP execution, local per-job filesystem storage (`./data/jobs/<job_id>/`) behind a thin storage seam, and a React + Vite + TypeScript SPA served as static assets by FastAPI. Browser A/B auditioning uses the Web Audio API with two pre-decoded `AudioBuffer`s (Original vs. Mastered 30 s Preview Segment) started at the exact same `AudioContext.currentTime` and toggled via dual `GainNode`s with a ~15 ms crossfade; full-track Mastering Job progress uses HTTP polling (`GET /jobs/{id}`).

## Considered Options

- **FastAPI + Celery/RQ + Redis in Docker Compose**: Rejected for Phase 1 — adds Docker Desktop and Redis setup friction on local Windows with no benefit for a single-machine local app.
- **Split Node/Next.js backend + Python FastAPI DSP service**: Rejected — doubles runtime management and adds local IPC overhead.
- **Jinja/HTMX + vanilla JS frontend**: Rejected — Web Audio dual-buffer A/B playback, waveform scrubbing, and debounced preview re-renders benefit strongly from typed React state.
- **Dual HTML `<audio>` elements for A/B preview**: Rejected — suffers from 10–50 ms browser playback desync and audible clicks when toggling.
- **WebSockets + MinIO/S3 emulator**: Rejected — unnecessary local infrastructure; HTTP polling and a thin local-disk storage interface preserve an easy future swap to S3/Redis if ever deployed to the cloud.

## Consequences

- One-command local startup (`uvicorn`) with zero external services (no Docker, Redis, or object store required).
- Control tweaks (intensity slider, Reference Profile, Platform Target) trigger debounced `POST /jobs/{id}/preview` calls that re-run `render()` only against the cached `MasteringPlan` JSON, keeping A/B feedback responsive.
- SQLite + local disk job folders preserve job history and QA reports across restarts while keeping the storage and queue boundaries swappable later.
