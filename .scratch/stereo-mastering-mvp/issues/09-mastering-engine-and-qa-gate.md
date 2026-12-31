# 09 — Two-phase Mastering Engine (analyze -> MasteringPlan -> render) & QA Gate

Status: resolved

## Parent

[spec.md](../spec.md)

## Area

- `src/mastering/engine/`
- `src/mastering/profiles/`
- `src/mastering/qa/`
- `tests/test_engine_and_qa.py`

## What to build

Implement the core two-phase mastering engine (`ADR-0001`), the 4 built-in **Reference Profiles**, and the mandatory **QA Gate**:

1. **Reference Profiles (`src/mastering/profiles/`):**
   - 4 built-in parametric JSON descriptors (`Balanced` default, `Warm`, `Punchy`, `Bright`) storing target 1/3-octave spectral envelope, target crest factor, and target M/S side ratio.
   - Descriptor extraction from an uploaded custom stereo reference track into the exact same `ReferenceProfile` schema.
2. **Phase 1 — `analyze(audio, sr, reference_profile) -> MasteringPlan` (`src/mastering/engine/`):**
   - Measure 1/3-octave Welch PSD envelope, BS.1770-4 integrated LUFS, crest factor, M/S side ratio, and stereo correlation `r`.
   - Fit 6-band parametric IIR EQ (1 low-shelf @ 90 Hz, 4 peaking @ 250 / 900 / 2800 / 6500 Hz, 1 high-shelf @ 12 kHz; Bristow-Johnson biquads, bounded `±6 dB` with mild L2 regularization) via `scipy.optimize.least_squares`. Keep biquad bypass guard `≤ 1e-12` (never `1e-4`) so finite-difference Jacobians do not collapse to zero.
   - Compute Giannoulis bus compressor parameters (`ratio 1.1:1–2.5:1`, `knee 4 dB`, `attack 15 ms`, `release 120 ms`) and M/S Side-gain delta (`±3 dB`).
   - Emit a JSON-serializable `MasteringPlan`.
3. **Phase 2 — `render(audio, sr, plan, controls, platform_target) -> RenderResult` (`src/mastering/engine/`):**
   - Parameter-delta scaling (`intensity ∈ [0.0, 1.0]`, default `0.7`) across EQ dB gains, compressor ratio, and M/S Side delta before final limiting (no dry/wet parallel blend).
   - 6-band IIR EQ (`sosfilt`), stereo-linked log-domain feed-forward bus compressor, and opt-in orthonormal M/S stereo enhancement (default OFF; when ON: ~110 Hz Side HPF + `r >= +0.2` mono-correlation guardrail).
   - Pipeline-owned closed-loop BS.1770-4 loudness alignment + 4× oversampled true-peak lookahead brickwall limiter (`soxr` `MQ` with fast-path sample-peak bypass when `< 0.7 × ceiling`).
   - **Platform Target** presets (`Spotify / SoundCloud / YouTube` `−14.0 / −1.0`, `Apple Music` `−16.0 / −1.0`, `Club / Loud` `−11.0 / −2.0`, and custom `−20.0..−8.0 LUFS` with automatic `−2.0 dBTP` ceiling guard above `−14.0 LUFS`).
4. **QA Gate (`src/mastering/qa/`):**
   - Re-read rendered output from disk and verify: (1) non-zero readable 2-channel container, (2) exact sample-rate & duration parity (exact sample count for lossless WAV/FLAC; codec-frame tolerance for OGG/OPUS), (3) zero `NaN`/`Inf` and 4× oversampled true peak `≤ target_dBTP + 0.05 dB` (hard fail `> 0.0 dBFS`), (4) BS.1770-4 LUFS within `±0.5 LU` (warn rather than distort on near-silent inputs).
   - Support 1 automatic conservative retry on marginal LUFS/dBTP overshoot; otherwise return structured failure report.

## Acceptance criteria

- [ ] `analyze()` produces non-zero, musically directional 6-band EQ gains on muddy and bright/thin synthetic mixes (regression test for the `1e-12` Jacobian guard) and round-trips cleanly through JSON.
- [ ] `render()` + **QA Gate** passes on synthetic mixes across `Balanced`, `Warm`, `Punchy`, and `Bright` profiles and custom reference tracks, hitting LUFS within `±0.5 LU` and 4× true peak `≤ target_dBTP + 0.05 dB`.
- [ ] Intensity sweep (`0%`, `35%`, `70%`, `100%`) scales monotonically while preserving LUFS accuracy and true-peak ceiling.
- [ ] Stereo-Image Enhancement enforces `r >= +0.2` mono correlation when enabled and leaves stereo width unchanged when OFF.
- [ ] Custom **Platform Target** hotter than `−14.0 LUFS` automatically tightens true-peak ceiling to `−2.0 dBTP`.
- [ ] **QA Gate** catches and fails corrupt/empty, clipped, wrong-duration, and out-of-spec files.

## Blocked by

08

## Trace

`holon: probe slice=#09 result=pass cycles=3 first-pass=yes`
`holon: vet slice=#09 result=rework round=1`
`holon: vet slice=#09 result=accepted round=2`
