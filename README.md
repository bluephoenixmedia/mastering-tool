# Stereo Mastering Studio

Local, zero-infrastructure stereo automated audio mastering web app and async REST API built on a strictly permissive-licensed DSP stack (`numpy`, `scipy`, `soundfile`, `pyloudnorm`, `soxr`, `FastAPI`, `SQLite`, and `React`/`Vite`/`TypeScript`).

## Features

- **Stereo-first deterministic reference matching:** Two-phase `analyze() -> MasteringPlan -> render()` seam using integrated 1/3-octave RTA spectral matching, 6-band parametric IIR EQ fitting, stereo-linked Giannoulis bus compression, subtle analog tape/tube warmth, opt-in M/S stereo enhancement (110 Hz Side HPF + `r >= +0.2` mono-correlation guardrail), and a pipeline-owned 4× oversampled BS.1770-4 true-peak lookahead limiter.
- **8 curated Reference Profiles + Custom Reference:**
  - `Balanced` (default), `Warm`, `Punchy`, `Bright`, `Club / Bass`, `Vocal Focus`, `Vintage Tape`, and `Acoustic / Dynamic` — or upload any stereo custom reference track.
- **Sample-aligned A/B Preview & True Bypass Controls:**
  - Auto-selected 30-second high-dynamic-range **Preview Segment** (click or drag on the waveform to reposition).
  - Dual-buffer Web Audio API `GainNode` A/B switching (~15 ms click-free crossfade) with **A/B Loudness Match** ON by default.
  - **Overall Bypass All (Exact Original)** toggle for instant unity-gain (`0.0 dB`) untouched comparison, plus independent ON/OFF toggles for **Reference Profile** and **Processing & Platform Target**.
  - **Live Preview Render Progress Bar** with rapid-click request cancellation and a live `Now audible` status indicator.
- **Spectral Analysis & Mastering Visualizer:** Live 28-band 1/3-octave SVG chart overlaying Input Track RTA, Reference Profile Target Spectrum, and Applied 6-Band EQ Curve (`±6 dB`), plus 6-band `±dB` badges and loudness, compression, analog warmth, and stereo/phase telemetry.
- **Platform Targets & Mandatory QA Gate:** `Spotify / SoundCloud / YouTube` (−14 LUFS / −1 dBTP), `Apple Music` (−16 LUFS / −1 dBTP), `Club / Loud` (−11 LUFS / −2 dBTP), and Custom (−20 to −8 LUFS with automatic −2 dBTP ceiling guard above −14 LUFS). Every export is re-read from disk to verify container integrity, duration parity, LUFS accuracy (±0.5 LU), and true-peak compliance before delivery.
- **Patent-free exports:** `24-bit WAV` (default), `16-bit WAV`, `24-bit FLAC`, and `OGG/OPUS`.

## Quick Start (One-Command Local Launch)

### Prerequisites
- Python 3.11–3.13 + [`uv`](https://docs.astral.sh/uv/)
- Node.js 20+ (to build the React frontend bundle)
- *(Optional)* An **LGPL** build of `ffmpeg` on `PATH` only if you want to upload `M4A`/`AAC` input tracks (`WAV`, `FLAC`, `AIFF`, `OGG`, `OPUS`, and `MP3` decode natively via `soundfile` with zero external binaries).

### 1. Build the Frontend Bundle
```bash
cd frontend
npm install
npm run build
cd ..
```

### 2. Launch the Local Studio
```bash
uv run mastering --open
```

By default this starts FastAPI serving both `/api/*` and the built React SPA at `http://127.0.0.1:8000`, storing SQLite state and job artifacts under `./data/`.

Options:
```bash
uv run mastering --help
# --host 127.0.0.1 --port 8000 --data-dir ./data --workers 2 --open
```

## Development Workflow

Run the FastAPI backend and Vite dev server (with `/api` proxy) in two terminals:

```bash
# Terminal 1 — Backend API
uv run mastering --port 8000

# Terminal 2 — Frontend Vite dev server (http://localhost:5173)
cd frontend
npm run dev
```

## Running Tests

```bash
# Backend + DSP + API + E2E smoke tests (pytest)
uv run pytest

# Frontend unit tests (vitest)
cd frontend
npm test
```

## Architecture & Docs

- Domain vocabulary: [LEXICON.md](./LEXICON.md)
- Architecture Decision Records: [ADR-0001](./docs/adr/0001-mastering-engine-seam-and-dsp-core.md), [ADR-0002](./docs/adr/0002-local-web-app-and-async-job-architecture.md)

## License

Released under the [MIT License](./LICENSE).

Core audio runtime dependencies (`soundfile`/`libsndfile` and `soxr`) are dynamically linked LGPL-2.1+ libraries; all other core dependencies are MIT or BSD-3-Clause. Optional `M4A`/`AAC` input decoding delegates to a user-installed external LGPL `ffmpeg` binary if present on `PATH`.
