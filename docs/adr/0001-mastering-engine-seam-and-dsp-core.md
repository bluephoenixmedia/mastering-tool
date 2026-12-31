---
status: accepted
---

# Two-Phase Permissive Python DSP Engine Seam

Phase 1 implements deterministic stereo reference-matching as a clean-room Python DSP pipeline (`scipy`, `numpy`, `pyloudnorm`, `soxr`) split behind a two-phase `analyze(input, reference_profile) -> MasteringPlan` and `render(input, plan, controls, platform_target) -> RenderResult` seam, using 6-band parametric IIR EQ fitting and a pipeline-owned 4× oversampled BS.1770-4 true-peak lookahead limiter. This satisfies our permissive-only dependency boundary (BSD-3/MIT/LGPL-2.1+), allows intensity-slider and Platform Target tweaks to re-render a 30 s Preview Segment without re-running analysis, and lets a V2 DDSP neural encoder plug in as an alternate `analyze()` backend emitting the same `MasteringPlan`.

## Considered Options

- **Matchering 2.0 (`sergree/matchering`)**: Rejected — upstream license is `GPL-3.0`, violating the permissive-only boundary (see [01-permissive-dsp-stack.md](../../.scratch/stereo-mastering-mvp/research/01-permissive-dsp-stack.md)).
- **`dasp-pytorch` on CPU for MVP**: Deferred to V2 — `Apache-2.0` and CPU-capable, but pulls in `torch`, has no limiter, and its `compressor()` currently ignores `release_ms`. Aligning our MVP EQ to 6-band parametric IIR keeps V2 adoption frictionless.
- **LGPL FFmpeg filtergraph**: Rejected for the core mastering chain — black-box filter coupling prevents clean reference-curve fitting, parameter-delta intensity scaling, and V2 DDSP swapping.
- **Minimum-phase or linear-phase FIR EQ matching**: Rejected for MVP — linear-phase FIR introduces transient pre-ringing; minimum-phase FIR is harder to inspect per band and risks narrow comb over-fitting.

## Consequences

- Zero `torch` or GPU dependency in Phase 1; all core DSP dependencies ship official `win_amd64` wheels.
- Any future engine backend (including V2 DDSP) automatically inherits the pipeline-owned closed-loop LUFS and 4× oversampled true-peak ceiling guarantees.
- Intensity scaling operates by scaling `MasteringPlan` deltas (`α * ΔG_dB`, ratio, M/S delta) before final limiting, avoiding dry/wet phase-cancellation artifacts.
