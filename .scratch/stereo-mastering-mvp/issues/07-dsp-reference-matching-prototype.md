# 07 — Prototype deterministic reference-matching chain on sample stereo tracks

Type: prototype
Status: resolved
Door: two-way
Blocked by: 03

## Question

Before committing to `/distill`, does the chosen permissive deterministic reference-matching engine (from `03`) produce clean, artifact-free stereo masters on real test tracks while hitting **Platform Target** LUFS/dBTP within tolerance and supporting smooth intensity-slider scaling?

## Deliverable

A throwaway prototype (on a `prototype/dsp-reference-matching` branch once git is initialized, or under `.scratch/stereo-mastering-mvp/prototype/`) that processes 2–3 test stereo tracks and reports:
- Measured input vs. output LUFS, dBTP, crest factor, spectral delta, and stereo width.
- Processing wall-clock time on local CPU for both a 30s **Preview Segment** and a full 3–4 minute track.
- Go / refine verdict on the DSP chain.

## Answer

**Door type:** Two-way door
**Verdict:** **GO** — permissive pure-Python DSP chain (`scipy`, `numpy`, `pyloudnorm`, `soxr`, `soundfile`) validated end-to-end on Windows CPU.
**Prototype location:** `local only (no git repo initialized yet)` — [dsp_prototype.py](../prototype/dsp_prototype.py) (runnable in one command via `uv run .scratch/stereo-mastering-mvp/prototype/dsp_prototype.py`; sample 24-bit WAV renders in `.scratch/stereo-mastering-mvp/prototype/out/`).

### Measured Results (48 kHz `float64` stereo)

| Track -> Profile (Target) | Preview Select | `analyze()` | 30 s `render()` | Input LUFS / Crest / `r` | Output LUFS / dBTP / Crest / `r` | QA Gate |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `01_muddy_quiet_acoustic` -> Balanced (−14 / −1) | 110 ms | 712 ms | 765 ms | −31.34 / 16.37 dB / 0.97 | **−14.00** / **−1.16** / 14.84 dB / 0.96 | **PASS** |
| `02_bright_thin_pop` -> Warm (−16 / −1, Stereo ON) | 87 ms | 533 ms | 889 ms | −21.92 / 18.48 dB / 0.12 | **−16.00** / **−2.44** / 15.82 dB / 0.25 | **PASS** |
| `03_dynamic_electronic` -> Punchy (−14 / −1, Stereo ON) | 78 ms | 631 ms | 1730 ms | −16.09 / 22.05 dB / 0.86 | **−14.02** / **−1.02** / 19.15 dB / 0.74 | **PASS** |
| **Full 210 s (3.5 min) track** -> Punchy (−14 / −1) | 377 ms | 2374 ms | **12.0 s** | −31.34 | **−14.05** / **−1.02** (exact 10,080,000 samples) | **PASS** |

### Intensity Sweep (0% -> 100%, `01_muddy_quiet_acoustic`, Balanced, −14 LUFS / −1 dBTP)
- `0%`: 475 ms | −14.00 LUFS | −1.80 dBTP | `r=0.97`
- `35%`: 710 ms | −14.00 LUFS | −1.05 dBTP | `r=0.96`
- `70%`: 710 ms | −14.00 LUFS | −1.13 dBTP | `r=0.94`
- `100%`: 714 ms | −14.00 LUFS | −1.27 dBTP | `r=0.91`

### Key Findings Carried Forward into `/distill`
1. **EQ Jacobian gotcha caught:** Never use a deadzone larger than `1e-12` inside `biquad_sos()` when optimizing with finite-difference `scipy.optimize.least_squares` (`diff_step ≈ 1.49e-8`), or the Jacobian collapses to zero and EQ bands freeze at `0.0 dB`.
2. **Limiter speed optimization:** Adding a fast-path sample-peak check (`< 0.7 * ceiling`) and using `soxr` `MQ` 4× oversampling inside the closed-loop limiter keeps 30 s preview renders around `0.5–0.9 s` (1.7 s under heavy limiting) and 3.5 min full renders around `12 s` on a single CPU core, while holding LUFS within `±0.05 LU` and true peak strictly `≤ target_dBTP`.

`holon: decision alternatives=2`

## Comments
