# 06 — Specify audio I/O codecs, Platform Targets, and QA Gate invariants

Type: grilling
Status: resolved
Door: two-way
Blocked by: 01

## Question

What exact audio I/O contract, **Platform Target** presets, and **QA Gate** invariants should the pipeline enforce?

Specifically:
1. **Input/output formats**: Lossless & lossy inputs (WAV, FLAC, AIFF, MP3, OGG/OPUS) vs. outputs (24-bit WAV, FLAC, OGG/OPUS — and whether MP3/AAC export is excluded or optional via system LGPL FFmpeg).
2. **Internal working format**: 32-bit vs. 64-bit float stereo PCM, sample-rate preservation (44.1 kHz / 48 kHz / 96 kHz) vs. internal resampling policy.
3. **Platform Targets**: Default Spotify/SoundCloud (−14 LUFS, −1 dBTP), Apple Music (−16 LUFS, −1 dBTP), and custom LUFS slider (with automatic −2 dBTP ceiling guard when targeting hotter than −14 LUFS).
4. **QA Gate tolerances**: Non-zero valid container header, duration parity tolerance (in samples/ms), LUFS accuracy tolerance (e.g., ±0.5 LU), true-peak ceiling enforcement (≤ target dBTP, zero NaN/Inf/clipped samples), and failure/retry behavior.

## Answer

**Door type:** Two-way door

**Decision:**
1. **Input & Export Formats:** Use `soundfile` (`libsndfile`) natively for WAV, FLAC, AIFF, OGG (Vorbis/Opus), and MP3 inputs (plus optional LGPL `FFmpeg` subprocess decode fallback *only* for M4A/AAC when installed). Export patent-unencumbered formats: **24-bit WAV (default)**, **16-bit WAV**, **24-bit FLAC**, and **OGG/OPUS** (no AAC export).
2. **Internal Working Format & Sample Rate:** Decode to internal `float64` 2-channel stereo PCM (upmix mono to dual-mono; reject `>2` channels with a clear error) and preserve native sample rates across 44.1 / 48 / 88.2 / 96 kHz (using `soxr` to resample to 48 kHz only if `< 44.1 kHz`).
3. **Platform Targets:**
   - **Spotify / SoundCloud / YouTube (default):** `−14.0 LUFS`, `−1.0 dBTP`
   - **Apple Music:** `−16.0 LUFS`, `−1.0 dBTP`
   - **Club / Loud (opt-in):** `−11.0 LUFS`, `−2.0 dBTP`
   - **Custom LUFS slider (`−20.0` to `−8.0 LUFS`):** `−1.0 dBTP` for `≤ −14.0 LUFS`, automatically tightening to `−2.0 dBTP` when targeting hotter than `−14.0 LUFS`.
4. **Mandatory QA Gate Invariants:** Re-read the exported file from disk and enforce: (1) non-zero valid readable container & 2 channels; (2) exact sample-rate match and duration parity (exact sample count for lossless WAV/FLAC; codec-frame tolerance for lossy OGG/OPUS); (3) zero `NaN`/`Inf` and re-measured 4× oversampled true peak `≤ target_dBTP + 0.05 dB` (hard fail on `> 0.0 dBFS`); (4) BS.1770-4 integrated LUFS within `±0.5 LU` of target (warn rather than distort on near-silent inputs). Allow 1 automatic conservative retry on marginal LUFS/dBTP overshoot; otherwise quarantine/delete the bad output and mark the job `failed` with the structured QA report.

**Alternatives weighed:** 2 I/O strategies (`soundfile` native + optional LGPL FFmpeg fallback vs. mandatory FFmpeg for all I/O), 2 sample-rate policies (preserve native 44.1–96 kHz vs. force-resample all to 48 kHz), 2 target models (3 presets + custom slider with automatic hot-master `−2 dBTP` guard vs. fixed `−14`/`−16` presets only), and strict re-read QA Gate with 1 conservative retry.

`holon: decision alternatives=2`

## Comments
