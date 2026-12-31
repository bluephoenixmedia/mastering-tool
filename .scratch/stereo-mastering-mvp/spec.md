# Spec: Local Stereo Automated Audio Mastering MVP

Status: ready-for-agent
Map: [map.md](./map.md)
ADRs: [ADR-0001](../../docs/adr/0001-mastering-engine-seam-and-dsp-core.md), [ADR-0002](../../docs/adr/0002-local-web-app-and-async-job-architecture.md)
Lexicon: [LEXICON.md](../../LEXICON.md)

## Problem Statement

Independent musicians and producers who want fast, consistent, streaming-ready stereo masters on their own machine face two poor options: pay-per-track cloud mastering services (opaque processing, recurring per-track cost, occasional corrupt exports, and discontinued legacy APIs like Dolby.io Music Mastering and CloudBounce) or manual DAW mastering chains that require specialized engineering time. There is no local, zero-infrastructure, permissive-licensed stereo mastering tool that offers deterministic reference matching, instant loudness-matched A/B auditioning, transparent controls, and hard output quality verification.

## Solution

Build a single-machine **local stereo automated mastering web application and async REST API** running on `localhost` with zero external infrastructure (no Docker, Redis, or cloud services). A user uploads a stereo audio track, automatically auditions a 30-second high-dynamic-range **Preview Segment** with sample-aligned, loudness-matched A/B switching in the browser, chooses one of 4 curated **Reference Profiles** (`Balanced`, `Warm`, `Punchy`, `Bright`) or uploads a custom reference track, dials in an **Intensity** slider (`0%–100%`), optional **Stereo-Image Enhancement**, and a **Platform Target** (`−14 LUFS`, `−16 LUFS`, `−11 LUFS`, or custom), and exports a verified stereo master that must pass a mandatory post-render **QA Gate** before delivery.

## User Stories

1. As a musician, I want to upload a stereo (or mono) audio file in standard lossless or lossy formats (`WAV`, `FLAC`, `AIFF`, `OGG`, `OPUS`, `MP3`, plus optional `M4A`/`AAC` via local LGPL FFmpeg), so that I can master tracks directly from my local library without manual format conversion.
2. As a musician, I want the app to automatically locate a representative 30-second high-dynamic-range **Preview Segment** (and let me reposition the 30-second window on the waveform), so that I can audition the most dynamic section of my track quickly before rendering the full export.
3. As a musician, I want sample-aligned, click-free A/B switching between the Original and Mastered **Preview Segment** with **A/B Loudness Match** enabled by default, so that I can judge tonal and dynamic improvements honestly without being fooled by sheer volume.
4. As a musician, I want to select from 4 built-in **Reference Profiles** (`Balanced` default, `Warm`, `Punchy`, `Bright`) or upload a custom reference track, so that my track matches either a curated aesthetic or a specific target reference.
5. As a musician, I want a continuous **Intensity** slider (`0%–100%`, default `70%`) and an opt-in **Stereo-Image Enhancement** toggle (OFF by default) that re-render the **Preview Segment** responsively without phase artifacts, so that I can fine-tune how strongly processing is applied.
6. As a musician, I want to choose a **Platform Target** (`Spotify / SoundCloud / YouTube` at `−14.0 LUFS / −1.0 dBTP`, `Apple Music` at `−16.0 LUFS / −1.0 dBTP`, `Club / Loud` at `−11.0 LUFS / −2.0 dBTP`, or a custom slider from `−20.0` to `−8.0 LUFS` with automatic `−2.0 dBTP` protection above `−14.0 LUFS`), so that my master translates cleanly to streaming platforms without unnecessary normalization penalty or inter-sample clipping.
7. As a musician, I want to export my full mastered track in patent-unencumbered formats (`24-bit WAV` default, `16-bit WAV`, `24-bit FLAC`, or `OGG/OPUS`) with an automated **QA Gate** verifying file integrity, duration parity, LUFS accuracy, and true-peak compliance, so that I never receive a corrupt, clipped, or out-of-spec master.
8. As a local user, I want my **Mastering Job** history, cached **Mastering Plans**, and QA reports persisted across restarts with a simple way to delete old jobs, so that I can revisit or clean up local renders effortlessly.

## Implementation Decisions

### 1. Permissive-Only Dependency Boundary
- **Allowed licenses:** Apache 2.0, MIT, BSD, and LGPL-2.1+ only.
- **Core Python DSP & I/O stack (all with official `win_amd64` wheels):** `numpy`, `scipy`, `soundfile` (`libsndfile` LGPL-2.1+), `soxr` (LGPL-2.1+), `pyloudnorm` (MIT).
- **Explicit exclusions:** `sergree/matchering` (`GPL-3.0`), `spotify/pedalboard` (`GPL-3.0`), `Essentia` (`AGPL-3.0` / non-commercial models), and `AAC` export (MPEG Audio SEP pool exposure).
- **Optional isolated boundary:** External system `FFmpeg` (LGPL-only build without `--enable-gpl` / `--enable-nonfree`) invoked via subprocess *only* as an optional decode fallback when a user uploads `M4A`/`AAC`.
- **V2 isolation:** `dasp-pytorch` (`Apache-2.0`) is kept out of Phase 1 (no `torch` dependency in MVP) and reserved as an optional V2 `analyze()` backend behind the engine seam.

### 2. Two-Phase Mastering Engine Seam (`ADR-0001`)
The core audio engine is structured as deep modules behind a two-phase contract:
- **`select_preview_segment(audio, sr, duration_sec=30.0) -> PreviewWindow`**: Deterministic $O(N)$ K-weighted sliding-window heuristic combining 3 s short-term loudness (`0.6` z-score weight) and local dynamic range (`0.4` z-score weight) over 10 Hz frames with silence gating (returns full track if `< 30 s`).
- **`analyze(audio, sr, reference_profile) -> MasteringPlan`**:
  - Extracts 1/3-octave smoothed spectral envelope (Welch PSD), ITU-R BS.1770-4 integrated LUFS (`pyloudnorm`), crest factor, M/S side-to-mid ratio, and stereo correlation `r`.
  - Fits a **6-band parametric IIR EQ** (1 low-shelf @ 90 Hz + 4 peaking @ 250, 900, 2800, 6500 Hz + 1 high-shelf @ 12 kHz; Bristow-Johnson biquads, bounded `±6 dB` with mild L2 regularization) via `scipy.optimize.least_squares`. *Prototype finding:* biquad bypass guard must stay `≤ 1e-12` (never `1e-4`) so finite-difference Jacobians do not collapse to zero.
  - Computes conservative feed-forward bus compressor settings (ratio `1.1:1–2.5:1` driven by positive crest-factor delta, 4 dB soft knee, 15 ms attack, 120 ms release) and M/S Side-gain delta clamped to `±3 dB`.
  - Emits a JSON-serializable **Mastering Plan** cached on disk per **Mastering Job**.
- **`render(audio, sr, plan, controls, platform_target) -> RenderResult`**:
  - Applies **parameter-delta scaling** (`α ∈ [0.0, 1.0]` scales EQ band dB gains, compressor ratio `1 + α(R − 1)`, and M/S Side delta before limiting — never dry/wet parallel blending, which causes comb-filtering).
  - Applies 6-band IIR EQ (`scipy.signal.sosfilt`), stereo-linked log-domain feed-forward bus compressor (Giannoulis et al.), and optional orthonormal M/S stereo enhancement (when toggled ON: ~110 Hz Side HPF to keep sub-bass mono-tight + `r >= +0.2` mono-correlation guardrail).
  - Passes audio to the **pipeline-owned final loudness & limiting stage**: 3-iteration closed-loop ITU-R BS.1770-4 loudness alignment + 4× oversampled true-peak lookahead brickwall limiter (`soxr` `MQ` with fast-path sample-peak bypass when `< 0.7 × ceiling`).

### 3. Reference Profiles & Controls
- **4 curated Reference Profiles** stored as parametric JSON descriptors (1/3-octave relative spectral shape, target crest factor, target M/S side ratio): `Balanced` (default), `Warm`, `Punchy`, `Bright`.
- **Custom Reference Track:** Mutually exclusive with curated profiles; extracts the exact same descriptor JSON schema on upload and re-runs `analyze()`.
- **Defaults:** `Balanced` profile, `Intensity = 70%`, `Stereo-Image Enhancement = OFF`, `A/B Loudness Match = ON`, `Platform Target = Spotify / SoundCloud / YouTube (−14.0 LUFS, −1.0 dBTP)`.

### 4. Audio I/O, Sample-Rate Policy & Mandatory QA Gate
- **Internal working format:** `float64` 2-channel stereo PCM. Mono inputs upmix cleanly to dual-mono; `>2` channels are rejected with a clear 400 validation error.
- **Sample-rate policy:** Preserve native sample rates across `44.1 / 48 / 88.2 / 96 kHz`; resample via `soxr` to `48 kHz` only if input is `< 44.1 kHz`.
- **Exports:** `24-bit WAV` (default), `16-bit WAV`, `24-bit FLAC`, `OGG/OPUS` via `soundfile`.
- **QA Gate (re-reads rendered file from disk before completing a job):**
  1. Non-zero file, valid readable container header, 2 channels.
  2. Exact sample-rate match and duration parity (exact sample count for lossless WAV/FLAC; codec-frame tolerance for lossy OGG/OPUS).
  3. Zero `NaN`/`Inf` samples; re-measured 4× oversampled true peak `≤ target_dBTP + 0.05 dB` and hard fail if `> 0.0 dBFS`.
  4. Re-measured BS.1770-4 integrated LUFS within `±0.5 LU` of the selected **Platform Target** (warn rather than distort on near-silent inputs below gating threshold).
  - **Failure handling:** Allow 1 automatic conservative retry on marginal LUFS/dBTP overshoot; otherwise delete/quarantine the bad output and mark the **Mastering Job** `failed` with the structured QA report.

### 5. Local Web App, Async Queue & A/B Preview Architecture (`ADR-0002`)
- **Backend & Queue:** Single-machine Python **FastAPI** server + **SQLite** job table + **`ProcessPoolExecutor`** CPU worker pool + per-job local filesystem folders (`./data/jobs/<job_id>/`) behind a thin storage interface.
- **REST API Contract (core endpoints):**
  - `POST /api/jobs` — upload input track (and optional custom reference), validate stereo/mono, select **Preview Segment**, run `analyze()`, persist **Mastering Plan** JSON, and return `job_id` + preview metadata.
  - `POST /api/jobs/{id}/preview` — accept `{profile_id | custom_ref, intensity, stereo_enhance, target_lufs, target_dbtp, start_sec?}`; re-run `analyze()` only if profile/reference changed, otherwise run `render()` only on the 30 s **Preview Segment** and return URLs + measured LUFS for Original and Mastered preview buffers.
  - `POST /api/jobs/{id}/export` — enqueue a full-track async **Mastering Job** in `ProcessPoolExecutor` with chosen export format, running `render()` + **QA Gate**.
  - `GET /api/jobs/{id}` — HTTP polling endpoint returning job status (`queued | processing | completed | failed`), progress stage, QA report, and download URL.
  - `GET /api/jobs` & `DELETE /api/jobs/{id}` — list job history and delete a job's SQLite record and local artifact folder.
- **Frontend:** **React + Vite + TypeScript** SPA (proxied to FastAPI in dev; built static bundle served directly by FastAPI on `localhost` for one-command local launch).
- **Web Audio A/B Player:** Pre-decodes Original and Mastered 30 s **Preview Segment** `AudioBuffer`s, starts both on the exact same `AudioContext.currentTime`, toggles via dual `GainNode`s with a ~15 ms click-free crossfade, applies client-side gain compensation on Original when **A/B Loudness Match** is ON, and debounces control changes (~250 ms) before calling `POST /api/jobs/{id}/preview`.

## Testing Decisions

- **Philosophy:** Test external behavior at high-level module seams rather than asserting internal DSP intermediate arrays or private helper functions.
- **Primary Testing Seams (3 seams):**
  1. **DSP Engine & QA Gate Seam (highest audio seam):** Drive `select_preview_segment()`, `analyze()`, `render()`, and `qa_gate()` end-to-end with deterministic synthetic stereo fixtures (quiet muddy mix, bright thin mix, high-crest transient mix, mono input, silent input, `<30 s` input, and `>2`-channel rejection). Verify external invariants: QA Gate PASS, LUFS within `±0.5 LU`, 4× oversampled true peak `≤ target_dBTP + 0.05 dB`, exact sample count for lossless exports, monotonic `0%–100%` intensity behavior, `r >= +0.2` correlation guardrail, and `analyze()` non-zero EQ fitting (regression guard for the prototype Jacobian finding).
  2. **FastAPI + SQLite + Storage API Seam:** Exercise the full HTTP lifecycle (`POST /api/jobs` → `POST /api/jobs/{id}/preview` → `POST /api/jobs/{id}/export` → poll `GET /api/jobs/{id}` → download verified WAV/FLAC → `DELETE /api/jobs/{id}`) against a temporary SQLite DB and temp job directory using FastAPI's test client.
  3. **Frontend Component / Controller Seam:** Unit/integration tests for control state, debounced preview requests, Platform Target automatic `−2.0 dBTP` ceiling guard above `−14.0 LUFS`, and Web Audio A/B gain-node toggling logic (with mocked `AudioContext`).
- **Prior art:** Greenfield repository — no existing test suite yet. Backend tests will use `pytest`; frontend tests will use `vitest`.

## Out of Scope

- **Dolby Atmos / spatial audio mastering** (ADM BWF, Dolby Atmos Renderer, −18 LKFS, binaural metadata, stereo-to-Atmos upmixing).
- **Legacy Dolby.io / Dolby OptiView API integration** and **CloudBounce** (shut down in 2025).
- **User accounts, authentication, multi-tenancy, and billing/credits/payments**.
- **Cloud deployment infrastructure** (Docker Compose, Redis, Celery/RQ, S3/MinIO, WebSockets).
- **Training or shipping a V2 DDSP neural model (`dasp-pytorch`)** or **stem-separation hybrid chain (`htdemucs`)** in Phase 1.
- **Commercial `AAC` encoding/export**.

## Further Notes

- Prototype verification ([07-dsp-reference-matching-prototype.md](./issues/07-dsp-reference-matching-prototype.md)) confirmed **GO** on local Windows CPU: 30 s preview renders in `~0.5–0.9 s` (up to `1.7 s` under heavy limiting), 3.5-minute 48 kHz full renders in `~12 s`, and 100% QA Gate pass within `±0.05 LU` and `≤ −1.02 dBTP`.
- Before running `/slice` and `/cultivate`, initialize `git` in this workspace so `slice/*` branches and `Holon-Slice` commit trailers work as configured in [docs/agents/pod.md](../../docs/agents/pod.md).
