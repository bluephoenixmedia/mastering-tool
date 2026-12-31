# 11 — React/Vite SPA shell, track upload, and Web Audio sample-aligned A/B player

Status: resolved

## Parent

[spec.md](../spec.md)

## Area

- `frontend/`

## What to build

Scaffold the **React + Vite + TypeScript + Vitest** frontend (`ADR-0002`, proxied to FastAPI in dev and configured to build static assets for FastAPI to serve locally) and build the upload + sample-aligned A/B preview foundation:

1. **Project scaffold & API client:**
   - Vite + React + TypeScript + Vitest setup with `/api` dev proxy to `http://127.0.0.1:8000` and typed API client matching Slice `10`.
2. **Track upload & waveform Preview Segment window:**
   - Drag-and-drop / file-picker upload for stereo/mono input tracks (displaying clear validation errors on failure).
   - Lightweight waveform visualization showing the full track and the highlighted 30-second **Preview Segment** window, allowing the user to reposition `start_sec` by clicking/dragging on the waveform.
3. **Web Audio API Dual-Buffer A/B Player:**
   - Pre-decode Original and Mastered 30 s **Preview Segment** WAVs into two `AudioBuffer`s.
   - Start both `AudioBufferSourceNode`s on the exact same `AudioContext.currentTime` and toggle A (Original) vs. B (Mastered) via dual `GainNode`s using a ~15 ms click-free linear crossfade.
   - **A/B Loudness Match toggle** (default **ON**): applies client-side gain compensation (`10 ** ((mastered_lufs - original_lufs) / 20)`) on the Original `GainNode` so A and B audition at equal perceived loudness.
   - Play/pause, loop toggle, and playback position indicator synced to the 30-second window.

## Acceptance criteria

- [ ] `npm run build` produces a clean static bundle and `npm test` (`vitest`) passes.
- [ ] Unit tests verify dual-buffer A/B `GainNode` toggling, ~15 ms crossfade scheduling, and **A/B Loudness Match** gain compensation math (with mocked `AudioContext`).
- [ ] Upload flow calls `POST /api/jobs` and loads Original + Mastered preview buffers into the A/B player.
- [ ] Repositioning the 30-second **Preview Segment** window emits the updated `start_sec` to the preview API.

## Blocked by

10

## Trace

`holon: probe slice=#11 result=pass cycles=2 first-pass=yes`
`holon: vet slice=#11 result=rework round=1`
`holon: vet slice=#11 result=accepted round=2`
