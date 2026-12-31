# 03 — Design mastering engine seam and permissive DSP core

Type: grilling
Status: resolved
Door: one-way
Blocked by: 01, 02

## Question

What is the core stereo mastering engine architecture and module seam for MVP so that:
1. Phase 1 runs deterministically on CPU with strictly permissive dependencies, and
2. V2 DDSP (`dasp-pytorch` parameter prediction) can plug in behind the same engine interface without rewriting the async worker, Preview Segment pipeline, or QA Gate?

## Alternatives to Weigh

- **A) Clean-room permissive Python DSP pipeline** (`scipy`/`numpy`/`pyloudnorm`) implementing spectral/dynamics/width matching + lookahead true-peak limiter behind a typed `MasteringEngine` protocol.
- **B) `dasp-pytorch` differentiable processor chain in deterministic mode** (parameterized EQ, compressor, stereo, limiter with deterministic parameter estimation for MVP, enabling seamless V2 neural parameter prediction).
- **C) Subprocess / native C++ DSP binary** behind an IPC seam for speed.

## Quorum Requirement (One-Way Door)

Requires linked primary-source findings from `01` and `02` plus an ADR in `docs/adr/` via `/define` before closing.

## Answer

**Door type:** One-way door
**Quorum signals:** Primary-source scout reports ([01-permissive-dsp-stack.md](../research/01-permissive-dsp-stack.md), [02-reference-matching-dsp.md](../research/02-reference-matching-dsp.md)) + [ADR-0001](../../../docs/adr/0001-mastering-engine-seam-and-dsp-core.md).

**Decision:**
1. **MVP DSP Core:** Clean-room permissive Python DSP (`scipy`, `numpy`, `pyloudnorm`, `soxr`) — zero `torch` dependency in MVP, full `win_amd64` wheel support, full control over compressor `release_ms` and true-peak limiting. `Matchering 2.0` (`GPL-3.0`) excluded; `dasp-pytorch` (`Apache-2.0`) isolated for V2; LGPL `FFmpeg` filtergraph rejected for core mastering.
2. **Engine Seam:** Two-phase `analyze(input_audio, reference_profile) -> MasteringPlan` and `render(input_audio, plan, controls, platform_target) -> RenderResult` contract (added `Mastering Plan` to `LEXICON.md`). Slider and target changes re-run `render()` only; V2 DDSP plugs in as an alternate `analyze()` backend.
3. **EQ Matching:** 6-band parametric IIR EQ fitting (1 low-shelf + 4 peaking + 1 high-shelf biquads via bounded `scipy.optimize.least_squares` + `sosfilt`), chosen over minimum-phase FIR and linear-phase FIR.
4. **Loudness & True-Peak Limiter Ownership:** Pipeline-owned shared final stage (4× oversampled ITU-R BS.1770-4 true-peak lookahead limiter + closed-loop LUFS normalization) shared across MVP and V2 engines.

**Alternatives weighed:** 3 core DSP engine options (clean-room Python DSP vs. `dasp-pytorch` CPU vs. LGPL FFmpeg filtergraph), 2 engine seam options (two-phase `MasteringPlan` vs. single opaque `master()`), 3 EQ architectures (6-band parametric IIR vs. min-phase FIR vs. linear-phase FIR), 2 limiter ownership models.

`holon: decision alternatives=3`

## Comments
