# 12 — Mastering controls, debounced preview re-render, and full export UX

Status: resolved

## Parent

[spec.md](../spec.md)

## Area

- `frontend/`

## What to build

Complete the local mastering studio UI on top of Slice `11`:

1. **Reference Profile & Custom Reference Controls:**
   - 4 curated **Reference Profile** cards (`Balanced` default, `Warm`, `Punchy`, `Bright`) plus a mutually exclusive **Custom Reference Track** upload control.
2. **Processing & Platform Target Controls:**
   - Continuous **Intensity** slider (`0%–100%`, default `70%`).
   - Opt-in **Stereo-Image Enhancement** toggle (default **OFF**).
   - **Platform Target** selector (`Spotify / SoundCloud / YouTube` `−14.0 LUFS / −1.0 dBTP` default, `Apple Music` `−16.0 LUFS / −1.0 dBTP`, `Club / Loud` `−11.0 LUFS / −2.0 dBTP`, and Custom LUFS slider `−20.0` to `−8.0 LUFS` that visibly reflects the automatic `−2.0 dBTP` ceiling guard above `−14.0 LUFS`).
   - Debounced (~250 ms) `POST /api/jobs/{id}/preview` re-render loop that hot-swaps the Mastered `AudioBuffer` cleanly without losing playback state, with a subtle loading indicator.
3. **Full-Track Export, QA Gate Badge & Job History:**
   - Export format selector (`24-bit WAV` default, `16-bit WAV`, `24-bit FLAC`, `OGG/OPUS`) triggering `POST /api/jobs/{id}/export`.
   - HTTP polling (`GET /api/jobs/{id}` every 500 ms) showing progress, **QA Gate** pass/fail badge with measured LUFS / dBTP / duration parity details, and one-click file download.
   - Local **Mastering Job** history list (`GET /api/jobs`) allowing the user to reopen a past job or delete it (`DELETE /api/jobs/{id}`).

## Acceptance criteria

- [ ] `npm run build` and `npm test` (`vitest`) pass cleanly.
- [ ] Unit tests verify default control state (`Balanced`, `70%`, Stereo OFF, Loudness Match ON, `−14 LUFS`), debounced preview calls, and automatic `−2.0 dBTP` display/payload guard when Custom LUFS is hotter than `−14.0`.
- [ ] Export flow polls `GET /api/jobs/{id}` until `completed` or `failed`, displays the structured **QA Gate** metrics, and enables download only when QA Gate passed.
- [ ] History drawer lists saved local jobs and removes deleted jobs from state.

## Blocked by

11

## Trace

`holon: probe slice=#12 result=pass cycles=2 first-pass=yes`
`holon: vet slice=#12 result=rework round=1`
`holon: vet slice=#12 result=accepted round=2`
