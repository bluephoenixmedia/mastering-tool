# Map: Local Stereo AI Audio Mastering MVP

Labels: `wayfinder:map`

## Destination

Ship a **local stereo automated audio mastering web app and async REST API** (running on the user's machine) that accepts stereo audio uploads, generates a 30-second high-dynamic-range A/B **Preview Segment**, applies deterministic reference-based mastering (4 curated **Reference Profiles** + optional custom user reference, intensity control, optional stereo-image toggle, **Platform Target** LUFS/dBTP limiting) using a permissive-licensed stack behind a clean engine seam for future DDSP (`dasp-pytorch`) upgrades, and enforces a mandatory **QA Gate** before exporting stereo audio.

## Notes

- **Source brief:** [AI Audio Mastering Tool Architecture.md](../../AI%20Audio%20Mastering%20Tool%20Architecture.md)
- **Domain lexicon:** [LEXICON.md](../../LEXICON.md)
- **Runtime posture:** Local app first (no cloud deployment, no commercial launch planned yet).
- **Licensing posture:** Enforce a commercial-ready permissive dependency boundary (Apache 2.0 / MIT / BSD / LGPL-only); exclude AGPL (`Essentia`), avoid GPL-3.0 in the core engine (`pedalboard`, GPL Matchering), and prefer patent-unencumbered export formats (WAV, FLAC, OGG/OPUS) over AAC.
- **Engine progression:** Deterministic reference-matching MVP on CPU behind a clean engine seam; DDSP (`dasp-pytorch`) parameter prediction deferred to V2.
- **Pod / governance:** Local-markdown tracker under `.scratch/stereo-mastering-mvp/`. Workspace is not yet a git repository (note: initialize git before cutting `slice/*` or `prototype/*` branches).
- **Skills to consult:** `scout` (research tickets), `prototype` (prototype tickets), `inquire` + `define` (grilling tickets), `distill` (once map is clear).

## Decisions so far

- [01 — Verify permissive DSP stack and Matchering 2.0 license](./issues/01-permissive-dsp-stack-and-matchering-license.md): Exclude GPL-3.0 Matchering 2.0 & `pedalboard`; keep `soundfile`/`scipy`/`numpy`/`soxr`/`pyloudnorm` (BSD-3/MIT/LGPL-2.1+) + isolated LGPL FFmpeg + clean-room 4× oversampled true-peak limiter; isolate `dasp-pytorch` (Apache 2.0, no limiter, `compressor` ignores `release_ms`) for V2.
- [02 — Research deterministic reference-matching DSP and intensity blending](./issues/02-reference-matching-and-intensity-dsp.md): 6-band parametric IIR EQ fitting (`scipy.optimize.least_squares` + `sosfilt`), Giannoulis log-domain bus compressor, orthonormal M/S width matching with correlation guardrail, 4× oversampled BS.1770-4 true-peak lookahead limiter, parameter-delta intensity scaling (avoids dry/wet comb filtering), and O(N) K-weighted 30s Preview Segment selector.
- [03 — Design mastering engine seam and permissive DSP core](./issues/03-mastering-engine-seam-and-dsp-core.md): Clean-room permissive Python DSP (`scipy`/`numpy`/`pyloudnorm`/`soxr`) behind a two-phase `analyze -> MasteringPlan -> render` seam, 6-band parametric IIR EQ, and a pipeline-owned 4× oversampled BS.1770-4 true-peak limiter ([ADR-0001](../../docs/adr/0001-mastering-engine-seam-and-dsp-core.md)).
- [05 — Choose local web app, async job queue, and A/B preview architecture](./issues/05-local-web-app-and-async-job-architecture.md): Single-machine FastAPI + SQLite + `ProcessPoolExecutor` + local per-job disk storage, React/Vite/TS SPA served by FastAPI, HTTP polling, and Web Audio API dual-buffer `GainNode` sample-aligned A/B preview ([ADR-0002](../../docs/adr/0002-local-web-app-and-async-job-architecture.md)).
- [04 — Define curated Reference Profiles, controls, and Preview Segment selection](./issues/04-curated-presets-and-preview-selection.md): 4 JSON-descriptor sonic profiles (`Balanced` default, `Warm`, `Punchy`, `Bright`) + mutually exclusive custom reference upload, `0–100%` (default `70%`) parameter-delta Intensity with A/B Loudness Match ON, opt-in Stereo-Image Enhancement (OFF by default, `±3 dB`, `r >= +0.2`, ~110 Hz Side HPF), and auto K-weighted 30 s Preview Segment with optional `start_sec` override.
- [06 — Specify audio I/O codecs, Platform Targets, and QA Gate invariants](./issues/06-audio-io-codecs-and-qa-guardrails.md): `soundfile` native I/O (+ optional LGPL FFmpeg decode for M4A/AAC), patent-free exports (24-bit WAV default, 16-bit WAV, 24-bit FLAC, OGG/OPUS), internal `float64` stereo preserving native 44.1–96 kHz, Platform Targets (−14/−16/−11/Custom with auto −2 dBTP guard > −14 LUFS), and mandatory 4-check re-read QA Gate with 1 conservative retry.
- [07 — Prototype deterministic reference-matching chain on sample stereo tracks](./issues/07-dsp-reference-matching-prototype.md): **GO** verdict on Windows CPU (`uv run` throwaway prototype): 100% QA Gate pass within `±0.05 LU` and `≤ −1.02 dBTP`, monotonic 0–100% intensity sweep, 30 s preview render ~0.5–0.9 s, 210 s full track ~12 s; caught biquad `1e-4` finite-difference Jacobian deadzone bug.

## Not yet specified

- How V2 DDSP (`dasp-pytorch`) training/inference artifacts would plug into the engine seam (deferred until V2).
- Automated audio quality regression test fixtures (synthetic + real-world test tracks) for CI/local verification.

## Out of scope

- **Dolby Atmos / spatial audio mastering** (ADM BWF, Dolby Atmos Renderer, −18 LKFS, binaural metadata, stereo-to-Atmos upmixing).
- **Legacy Dolby.io / Dolby OptiView API integration** (undocumented/enterprise-only) and **CloudBounce** (shut down in 2025).
- **User accounts, authentication, multi-tenancy, and billing/credits/payments**.
- **Training or shipping a V2 DDSP neural model** or **stem-separation hybrid chain (`htdemucs`)** in Phase 1.

## Frontier Tickets

- [01 — Verify permissive DSP stack and Matchering 2.0 license](./issues/01-permissive-dsp-stack-and-matchering-license.md) (`research`, **resolved**)
- [02 — Research deterministic reference-matching DSP and intensity blending](./issues/02-reference-matching-and-intensity-dsp.md) (`research`, **resolved**)
- [03 — Design mastering engine seam and permissive DSP core](./issues/03-mastering-engine-seam-and-dsp-core.md) (`grilling`, one-way door, **resolved**)
- [04 — Define curated Reference Profiles, controls, and Preview Segment selection](./issues/04-curated-presets-and-preview-selection.md) (`grilling`, two-way door, **resolved**)
- [05 — Choose local web app, async job queue, and A/B preview architecture](./issues/05-local-web-app-and-async-job-architecture.md) (`grilling`, one-way door, **resolved**)
- [06 — Specify audio I/O codecs, Platform Targets, and QA Gate invariants](./issues/06-audio-io-codecs-and-qa-guardrails.md) (`grilling`, two-way door, **resolved**)
- [07 — Prototype deterministic reference-matching chain on sample stereo tracks](./issues/07-dsp-reference-matching-prototype.md) (`prototype`, two-way door, **resolved**)
