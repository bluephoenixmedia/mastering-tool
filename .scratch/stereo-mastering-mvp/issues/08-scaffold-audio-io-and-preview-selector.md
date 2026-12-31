# 08 — Project scaffold, Audio I/O, and Preview Segment selector

Status: resolved

## Parent

[spec.md](../spec.md)

## Area

- `pyproject.toml`
- `src/mastering/__init__.py`
- `src/mastering/io/`
- `src/mastering/preview/`
- `tests/test_io_and_preview.py`

## What to build

Set up the Python project (`pyproject.toml` managed with `uv`, strictly permissive dependencies: `numpy`, `scipy`, `soundfile`, `pyloudnorm`, `soxr`, plus `pytest` dev dependency) and implement the Audio I/O and **Preview Segment** modules:

1. **Audio decoding (`src/mastering/io/`):**
   - Decode `WAV`, `FLAC`, `AIFF`, `OGG` (Vorbis/Opus), and `MP3` natively via `soundfile` (`libsndfile`) into `float64` 2-channel stereo PCM.
   - Optional isolated LGPL `FFmpeg` subprocess decode fallback *only* for `M4A`/`AAC` when `ffmpeg` is available on `PATH` (clear error if missing).
   - Upmix mono inputs cleanly to dual-mono stereo; reject `>2` channels with a typed validation error.
   - Preserve native sample rates across `44.1 / 48 / 88.2 / 96 kHz`; resample to `48 kHz` via `soxr` only if input sample rate is `< 44.1 kHz`.
2. **Audio encoding (`src/mastering/io/`):**
   - Export patent-unencumbered stereo formats via `soundfile`: `24-bit WAV` (`PCM_24`, default), `16-bit WAV` (`PCM_16`), `24-bit FLAC`, and `OGG/OPUS`.
3. **Preview Segment selector (`src/mastering/preview/`):**
   - Deterministic $O(N)$ K-weighted sliding-window selector over 10 Hz frames combining 3 s short-term loudness (`0.6` z-score weight) and local dynamic range (`0.4` z-score weight) with silence gating, returning `start_sec` and the 30-second stereo slice (or full track if `< 30 s`).

## Acceptance criteria

- [ ] `uv run pytest` runs cleanly and passes on Windows with zero GPL/AGPL dependencies in `pyproject.toml`.
- [ ] Mono inputs decode to 2-channel `float64` stereo; `>2`-channel inputs raise a clear validation error.
- [ ] Standard sample rates (`44.1 / 48 / 88.2 / 96 kHz`) are preserved; `< 44.1 kHz` inputs resample cleanly to `48 kHz`.
- [ ] Round-trip write/read succeeds for `24-bit WAV`, `16-bit WAV`, `24-bit FLAC`, and `OGG/OPUS`.
- [ ] **Preview Segment** selector picks the high-dynamic-range chorus region on a synthetic quiet-verse/loud-chorus test track and returns the full audio when track length is `< 30 s`.

## Blocked by

None

## Trace

`holon: probe slice=#08 result=pass cycles=2 first-pass=yes`
`holon: vet slice=#08 result=rework round=1`
`holon: vet slice=#08 result=accepted round=2`
