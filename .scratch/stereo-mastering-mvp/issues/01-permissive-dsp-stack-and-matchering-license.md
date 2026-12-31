# 01 — Verify permissive DSP stack and Matchering 2.0 license

Type: research
Status: resolved
Door: quorum-input (feeds one-way door 03 and two-way door 06)

## Question

Which candidate Python/C audio libraries for stereo mastering strictly satisfy our permissive dependency boundary (Apache 2.0 / MIT / BSD / LGPL-only, no GPL-3.0 or AGPL-3.0)?

Specifically, verify against primary upstream sources (`LICENSE` files, official docs, PyPI/GitHub repos):
1. **Matchering 2.0** (`sergree/matchering`): What is its exact license? If GPL-3.0, confirm that we cannot bundle or fork it under a permissive-only policy.
2. **dasp-pytorch** (`csteinmetz1/dasp-pytorch`): Confirm Apache 2.0 license and whether its DSP modules (EQ, compressor, limiter/gain, stereo) can run deterministically on CPU without neural weights.
3. **pyloudnorm** (`csteinmetz1/pyloudnorm`): Confirm MIT license and ITU-R BS.1770-4 compliance (and whether it measures true peak dBTP natively or requires oversampling).
4. **Audio I/O & resampling**: Verify licenses and Windows/Python ergonomics for `soundfile` (`libsndfile`, LGPL-2.1+), `scipy` (BSD-3), `numpy` (BSD-3), `soxr` / `resampy`, and **FFmpeg** (LGPL-2.1+ build flags vs. GPL/nonfree components).
5. **True-peak limiting**: Identify permissive-licensed Python/C++ options (or clean-room `scipy`/`numpy` oversampled peak limiter) vs. GPL-3.0 `pedalboard`.

## Acceptance Criteria

- Primary-source citations (exact repo URLs and license files) for every library checked.
- Clear keep / exclude / isolate recommendation matrix for our permissive-only stack.
- Findings captured in `.scratch/stereo-mastering-mvp/research/01-permissive-dsp-stack.md` and linked here.

## Comments

## Answer

Location: local only (no git repo initialized yet)
Full primary-source report: [01-permissive-dsp-stack.md](../research/01-permissive-dsp-stack.md)

### Executive Summary

1. **Matchering 2.0 (`sergree/matchering`) — EXCLUDE:** Upstream `LICENSE` is **GPL-3.0** (`GPL-3.0-or-later` on PyPI). Cannot be bundled, imported, or forked under our permissive-only policy.
2. **`dasp-pytorch` (`csteinmetz1/dasp-pytorch`) — ISOLATE (OPTIONAL):** Confirmed **Apache-2.0** and deterministic on CPU without neural weights (`gain`, `parametric_eq`, `compressor`, `stereo_widener`, `stereo_panner`; only `noise_shaped_reverberation` uses `torch.randn`). However, primary-source inspection of `dasp_pytorch/functional.py` shows it has **no limiter**, `compressor()` **ignores `release_ms`** (single-constant FSM approximation), and it pulls in `torch`. Keep optional behind an interface rather than as a mandatory core dependency.
3. **`pyloudnorm` (`csteinmetz1/pyloudnorm`) — KEEP:** Confirmed **MIT** and ITU-R BS.1770-4 compliant (`integrated_loudness`, `loudness_range`). Does **not** measure true peak (dBTP) natively (`normalize.peak` is sample-peak only); pair with 4× oversampling via `soxr` or `scipy.signal.resample_poly` (or `libebur128` / FFmpeg LGPL `ebur128=peak=true`).
4. **Audio I/O & Resampling — KEEP `soundfile` + `scipy` + `numpy` + `soxr`, ISOLATE LGPL FFmpeg:**
   - `soundfile` (**BSD-3-Clause**) bundles dynamically linked `libsndfile` (**LGPL-2.1+**) in official `win_amd64` wheels.
   - `scipy` (**BSD-3-Clause**), `numpy` (**BSD-3-Clause**), and `soxr` (**LGPL-2.1-or-later**) all ship official `win_amd64` wheels. Skip `resampy` (**ISC**, heavier due to `numba`).
   - **FFmpeg** is **LGPL-2.1+** by default (`af_alimiter`, `af_loudnorm`, `f_ebur128`, `af_aresample` are all LGPL-2.1+), provided it is built **without `--enable-gpl` and without `--enable-nonfree`**. Isolate as an external subprocess for non-libsndfile codec I/O.
5. **True-Peak Limiting — KEEP clean-room oversampled limiter (`scipy`/`numpy`/`soxr`); EXCLUDE `pedalboard` (GPL-3.0), `damp` (AGPL-3.0), `OfflineLimiter` (GPL-2.0):** Primary recommendation is a clean-room 4× oversampled lookahead true-peak limiter built on `scipy` + `numpy` + `soxr`, optionally benchmarked against `Sytronik/sf-limiter` (**MIT**, Rust `win_amd64` wheel, immature/0 stars) or LGPL FFmpeg `loudnorm`/oversampled `alimiter`.
