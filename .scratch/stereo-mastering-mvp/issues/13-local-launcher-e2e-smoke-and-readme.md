# 13 — One-command local launcher, end-to-end smoke test, and README

Status: resolved

## Parent

[spec.md](../spec.md)

## Area

- `pyproject.toml`
- `src/mastering/cli.py`
- `tests/test_e2e_smoke.py`
- `README.md`

## What to build

Tie the backend and built React SPA together into a frictionless local experience:

1. **One-command local launcher (`src/mastering/cli.py`, `pyproject.toml`):**
   - Console entrypoint (`uv run mastering`) that launches FastAPI via `uvicorn` on `127.0.0.1:8000` (configurable `--host`, `--port`, `--data-dir`), serves the built frontend static bundle automatically, and prints the local URL (with optional `--open` flag to launch the browser).
2. **End-to-end smoke test (`tests/test_e2e_smoke.py`):**
   - Starts the FastAPI app against a temp data dir, uploads a synthetic 45 s stereo WAV, verifies initial 30 s **Preview Segment** + A/B preview buffers, submits a debounced-style intensity (`85%`) + Stereo-Image ON + Apple Music (`−16 LUFS`) preview update, triggers a full-track `24-bit WAV` export, polls until `completed`, verifies **QA Gate** `passed: true` (`LUFS` within `±0.5 LU`, `dBTP <= -1.0`, exact sample count), downloads the exported file, and deletes the job cleanly.
3. **Documentation (`README.md`):**
   - Concise local setup, dev mode (FastAPI + Vite), production local launch (`uv run mastering`), optional LGPL FFmpeg note for M4A/AAC decode, and test commands (`uv run pytest`, `npm test`).

## Acceptance criteria

- [ ] `uv run mastering --help` works cleanly and starts the local server serving both `/api/*` and the built SPA on `localhost`.
- [ ] `uv run pytest` (including `tests/test_e2e_smoke.py`) passes end-to-end.
- [ ] `README.md` accurately documents single-command local startup, dev workflow, and testing commands.

## Blocked by

12

## Trace

`holon: probe slice=#13 result=pass cycles=1 first-pass=yes`
`holon: vet slice=#13 result=rework round=1`
`holon: vet slice=#13 result=accepted round=2`
