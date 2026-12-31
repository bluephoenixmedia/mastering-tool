# 02 — Research deterministic reference-matching DSP and intensity blending

Type: research
Status: resolved
Door: quorum-input (feeds one-way door 03 and two-way door 04)

## Question

How should a permissive, CPU-only deterministic reference-matching mastering pipeline implement its core DSP stages, and what are the concrete engineering trade-offs for the **intensity slider** and **Preview Segment** selection?

Investigate against primary sources (official docs, academic papers, ITU-R BS.1770-4 spec, `dasp-pytorch` / `scipy.signal` docs):
1. **Spectral / EQ matching**: Minimum-phase vs. linear-phase FIR/FFT matching vs. parametric EQ fitting (e.g., `dasp-pytorch` 6-band parametric EQ) — trade-offs in pre-ringing, phase coherence, and CPU latency.
2. **Dynamics & stereo width matching**: Matching RMS/LUFS, crest factor, and mid/side stereo width deterministically without black-box artifacts.
3. **True-peak limiting & loudness normalization**: 4x oversampled true-peak measurement (ITU-R BS.1770-4 Annex 2) + brickwall/lookahead limiting to hit −14 / −16 LUFS and −1 / −2 dBTP ceilings cleanly.
4. **Intensity slider mechanics**: Compare (A) dry/wet parallel blend (and its phase-cancellation risks with minimum-phase EQ) vs. (B) parameter-delta scaling (interpolating EQ gains, compression ratio/threshold, and width delta toward 0% = bypass) while keeping loudness-matched A/B auditioning fair.
5. **30-second high-dynamic-range Preview Segment selection**: Simple, fast deterministic heuristic (e.g., sliding window over short-term LUFS / RMS energy + dynamic range variance) to locate a representative chorus/transition section.

## Acceptance Criteria

- Primary-source citations for each DSP mechanism and standard.
- At least 2 genuinely distinct options contrasted for EQ matching and intensity control.
- Findings captured in `.scratch/stereo-mastering-mvp/research/02-reference-matching-dsp.md` and linked here.

## Comments

## Answer

**Location:** local only (no git repo initialized yet)  
**Full cited findings:** [02-reference-matching-dsp.md](../research/02-reference-matching-dsp.md)

### Executive Summary

1. **Spectral / EQ Matching:** Contrasted three deterministic options—linear-phase FIR (`firwin2` + `oaconvolve`), minimum-phase FIR (`firwin2` → `minimum_phase(..., method='homomorphic', half=False)`), and 6-band parametric IIR biquad fitting (Bristow-Johnson Audio EQ Cookbook via `scipy.signal.sosfilt` / `least_squares` or `dasp-pytorch`). **6-band parametric IIR** is the strongest MVP baseline: zero pre-ringing, inherent regularization against comb-like overfitting, trivial intensity scaling (`α * dBgain`), and <20 ms CPU render per 30 s clip. If higher spectral resolution is needed, use **minimum-phase FIR** with `half=False` (avoiding the SciPy ≥ 1.14 `half=True` square-root magnitude trap) rather than linear-phase FIR, which causes pre-ringing on percussive transients.
2. **Dynamics & Stereo Width Matching:** Use a feed-forward mastering bus compressor with log-domain level detection *after* the static gain computer (Giannoulis, Massberg & Reiss, JAES 2012), mapping positive crest-factor / LRA deltas (`CF_target - CF_ref > 0`) into conservative ratio/knee bounds with stereo-linked sidechain. Match M/S stereo width via clamped Side-channel gain (`±3 dB`) with a stereo correlation guardrail (`r ≥ +0.2`) and optional Side high-pass (~100–120 Hz) for mono sub-bass stability.
3. **True-Peak Limiting & Loudness Normalization:** `pyloudnorm` implements ITU-R BS.1770-4 Annex 1 integrated loudness but **does not** implement Annex 2 true-peak measurement. Implement 4× oversampled true-peak detection (ITU-R BS.1770-4 Annex 2 48-tap polyphase FIR or `scipy.signal.resample_poly(..., up=4, down=1)`) driving a lookahead (1.5–5 ms) brickwall limiter inside a 2–3 iteration closed loop to converge within ±0.1 LU of −14 / −16 LUFS while strictly respecting −1 / −2 dBTP ceilings (AES TD1008).
4. **Intensity Slider Mechanics:** **Parameter-delta scaling (Option B)** strictly outperforms dry/wet parallel blending (Option A). Parallel blending with minimum-phase EQ causes phase-cancellation notches wherever phase shift approaches ±π and breaks true-peak ceiling guarantees. Scaling EQ gains, compression ratio/threshold delta, and M/S width delta monotonically from `α = 0` (bypass) to `α = 1` (full match)—paired with loudness-matched A/B auditioning—eliminates comb artifacts and loudness bias while re-rendering a 30 s preview in ~150–400 ms on CPU.
5. **30-Second Preview Segment Selection:** Use an $O(N)$ sliding-window heuristic over K-weighted 3 s short-term loudness (EBU Tech 3342) and 400 ms momentary loudness (ITU-R BS.1770-4), maximizing a z-normalized blend of window mean loudness (`0.6`) and local dynamic range / LRA variance (`0.4`) with silence gating and deterministic earliest-timestamp tie-breaking (<50 ms on CPU).
