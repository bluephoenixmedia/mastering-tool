# 05 — Choose local web app, async job queue, and A/B preview architecture

Type: grilling
Status: resolved
Door: one-way

## Question

What local runtime stack, async **Mastering Job** orchestration, and browser A/B preview architecture should power the local web app?

## Alternatives to Weigh

- **A) Single-machine zero-infra stack**: Python FastAPI backend + SQLite job state + `ProcessPoolExecutor` / background worker process + local filesystem storage + lightweight React/Vite (or vanilla/HTMX) web UI using Web Audio API for sample-aligned A/B switching.
- **B) Containerized queue topology**: FastAPI + Celery/RQ + Redis + worker container via Docker Compose (heavier local setup, mirrors production SaaS).
- **C) Split Node/Next.js frontend + Python FastAPI DSP service**.

## Quorum Requirement (One-Way Door)

Requires weighing >=2 genuine alternatives and recording an ADR in `docs/adr/` via `/define` (or a quick `scout`/`prototype` check on Windows local ergonomics) before closing.

## Answer

**Door type:** One-way door
**Quorum signal:** [ADR-0002](../../../docs/adr/0002-local-web-app-and-async-job-architecture.md) + 3 architectural topologies weighed.

**Decision:**
1. **Backend & Queue:** Single-machine zero-infra stack — FastAPI + SQLite job table + `ProcessPoolExecutor` CPU worker pool + per-job local filesystem folders (`./data/jobs/<job_id>/`) behind a thin storage interface.
2. **Frontend & Packaging:** React + Vite + TypeScript SPA (proxied to FastAPI in dev; built static assets served directly by FastAPI on `localhost` for one-command local use).
3. **A/B Preview Playback:** Web Audio API with two pre-decoded `AudioBuffer`s (Original vs. Mastered 30 s Preview Segment) started on the exact same `AudioContext.currentTime`, toggled via dual `GainNode`s with a ~15 ms click-free crossfade, and updated via debounced `POST /jobs/{id}/preview` calls reusing the cached `MasteringPlan`.
4. **Job Status & Storage:** HTTP polling (`GET /jobs/{id}`) + local per-job disk folders (input, `MasteringPlan` JSON, Preview Segments, exported master, QA report) with a manual cleanup/delete endpoint.

**Alternatives weighed:** 3 backend/queue topologies (FastAPI+SQLite+ProcessPoolExecutor vs. FastAPI+Celery/RQ+Redis in Docker vs. split Node/Next.js + FastAPI), 3 frontend options (React+Vite+TS vs. Jinja+HTMX vs. Tauri/Electron), 2 A/B playback approaches (Web Audio dual-buffer `GainNode` vs. dual `<audio>` tags), 2 status/storage designs (HTTP polling + local disk vs. WebSockets + MinIO/S3).

`holon: decision alternatives=3`

## Comments
