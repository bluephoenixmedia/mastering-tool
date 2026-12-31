# Research 01 — Permissive DSP Stack & Matchering 2.0 License Audit

Date: 2026-12-31
Ticket: [01-permissive-dsp-stack-and-matchering-license.md](../issues/01-permissive-dsp-stack-and-matchering-license.md)
Feeds: One-way door 03, Two-way door 06
Policy boundary: **Apache-2.0 / MIT / BSD / ISC / LGPL-2.1+ only** (no GPL-2.0, GPL-3.0, AGPL-3.0, or unredistributable `--enable-nonfree` builds).

---

## 1. Matchering 2.0 (`sergree/matchering`)

- **Repository:** https://github.com/sergree/matchering
- **Upstream license file:** https://raw.githubusercontent.com/sergree/matchering/master/LICENSE — **GNU General Public License v3.0 (GPL-3.0)** (PyPI `matchering==2.1.0` declares `GPL-3.0-or-later`).
- **Implication:** **EXCLUDE.** Under our permissive-only dependency policy, we cannot bundle, link, import, or fork `sergree/matchering` (including its `hyrax` brickwall limiter or reference-matching code) into our application or distributable package. Any reference-matching or mastering logic must be clean-room implemented on permissive libraries.

---

## 2. `dasp-pytorch` (`csteinmetz1/dasp-pytorch`)

- **Repository:** https://github.com/csteinmetz1/dasp-pytorch
- **Upstream license file:** https://raw.githubusercontent.com/csteinmetz1/dasp-pytorch/main/LICENSE — **Apache License 2.0 (`Apache-2.0`)**.
- **PyPI metadata:** `dasp-pytorch==0.0.1` (`py3-none-any.whl`), dependencies: `torch`, `numpy`, `scipy` (`pyproject.toml` / `setup.py`).
- **CPU determinism & neural weights check (verified against `dasp_pytorch/functional.py` and `dasp_pytorch/modules.py`):**
  - **No neural weights:** All processors are explicit parametric DSP equations; there are no pretrained weights or neural network layers.
  - **Deterministic on CPU:** `gain`, `parametric_eq` (6-band: low-shelf + 4 peaking bands + high-shelf), `compressor`, `stereo_widener` (mid/side), `stereo_panner`, `stereo_bus`, and `distortion` run deterministically on CPU tensors without randomness. (Only `noise_shaped_reverberation` calls `torch.randn`.)
- **Important engineering caveats found in primary source (`dasp_pytorch/functional.py`):**
  - **No limiter:** There is no peak or true-peak limiter in `dasp-pytorch`. (`graphic_eq` and `expander` also raise `NotImplementedError`.)
  - **Compressor approximation:** `compressor()` (lines 339–344, 380) uses a single-time-constant smoothing approximation via FFT frequency sampling (`lfilter_via_fsm`) and explicitly **ignores `release_ms`** (`# note that release time constant is not used in the smoothing filter`).
  - **Heavy runtime footprint:** Pulling in `torch` solely for non-differentiable inference adds significant Windows install/packaging weight unless we actively use autodiff optimization.
- **Recommendation:** **KEEP (OPTIONAL / CONDITIONAL).** Legally compliant (`Apache-2.0`), deterministic on CPU without neural weights. Use only if we adopt differentiable parameter optimization; for deterministic mastering DSP without PyTorch overhead (and with proper attack/release ballistics), clean-room `scipy`/`numpy` biquads and dynamics are cleaner and lighter.

---

## 3. `pyloudnorm` (`csteinmetz1/pyloudnorm`)

- **Repository:** https://github.com/csteinmetz1/pyloudnorm
- **Upstream license file:** https://raw.githubusercontent.com/csteinmetz1/pyloudnorm/master/LICENSE — **MIT License (`MIT`)**.
- **PyPI metadata:** `pyloudnorm==0.2.0` (`py3-none-any.whl`).
- **ITU-R BS.1770-4 & True Peak (dBTP) check (verified against `pyloudnorm/meter.py` and `pyloudnorm/normalize.py`):**
  - **ITU-R BS.1770-4 compliance:** `Meter` defaults to ITU-R BS.1770-4 (`K-weighting` high-shelf + high-pass IIR filters, 400 ms gating blocks, 75% overlap, -70 LKFS absolute gate, -10 dB relative gate, channel weights `[1.0, 1.0, 1.0, 1.41, 1.41]`). Also implements `loudness_range()` (EBU R128 LRA).
  - **No native true-peak (dBTP) measurement:** `Meter` exposes only `integrated_loudness()` and `loudness_range()`. `normalize.peak()` measures **sample peak** (`np.max(np.abs(data))`), not inter-sample true peak.
  - **How to measure dBTP alongside `pyloudnorm`:** Either (a) 4× oversample with `soxr` or `scipy.signal.resample_poly` (ITU-R BS.1770-4 Annex 2 specifies 4× oversampling at ≥192 kHz for 48 kHz audio with a 48-tap/12-tap-per-phase low-pass FIR) and take `20 * log10(max(abs(y_os)))`, or (b) use `libebur128` (MIT) / FFmpeg's LGPL `ebur128=peak=true` filter.
- **Recommendation:** **KEEP** for integrated LUFS & LRA metering, paired with explicit 4× oversampled true-peak measurement (via `soxr`/`scipy` or `libebur128`).

---

## 4. Audio I/O & Resampling

| Library | Primary Repo & License File | Exact License | PyPI / Windows Ergonomics | Notes |
| --- | --- | --- | --- | --- |
| `soundfile` (`python-soundfile`) | https://github.com/bastibe/python-soundfile (`LICENSE`) | **BSD-3-Clause** | `soundfile==0.14.0`; prebuilt `win_amd64`, `win32`, `win_arm64` wheels bundling `libsndfile` | Zero-compile install on Windows; best ergonomic Python I/O for WAV/FLAC/OGG/MP3 (via bundled `libsndfile`). |
| `libsndfile` (bundled by `soundfile`) | https://github.com/libsndfile/libsndfile (`COPYING`) | **LGPL-2.1+** (`LGPL-2.1-or-later`) | Dynamically linked `.dll` inside `soundfile` Windows wheels | Dynamic linking satisfies LGPL-2.1+ relinking/replacement obligation. |
| `scipy` | https://github.com/scipy/scipy (`LICENSE.txt`) | **BSD-3-Clause** | `scipy==1.18.1`; official `win_amd64` wheels | Provides `scipy.signal` (`sosfilt`, `sosfiltfilt`, `resample_poly`, IIR/FIR design) for clean-room mastering DSP. |
| `numpy` | https://github.com/numpy/numpy (`LICENSE.txt`) | **BSD-3-Clause** (PyPI SPDX: `BSD-3-Clause AND 0BSD AND MIT AND CC0-1.0`) | `numpy==2.6.0`; official `win_amd64` wheels | Core array math; zero license risk. |
| `soxr` (`python-soxr`) | https://github.com/dofuuz/python-soxr (`LICENSE.txt`, `COPYING.LGPL`) | **LGPL-2.1-or-later** | `soxr==1.2.0`; official `win_amd64` wheels (CPython 3.10+) | Fast, high-quality C resampler (wraps `libsoxr`, LGPL-2.1+); ideal for sample-rate conversion and 4× oversampling. |
| `resampy` | https://github.com/bmcfee/resampy (`LICENSE`) | **ISC** | `resampy==0.4.3`; `py3-none-any.whl`, depends on `numba >= 0.53` | Permissive, but `numba` JIT adds cold-start latency and heavy LLVM dependency; `soxr` or `scipy.signal.resample_poly` are faster and leaner. |
| **FFmpeg** | https://github.com/FFmpeg/FFmpeg (`LICENSE.md`) & https://ffmpeg.org/legal.html | **LGPL-2.1+** by default | Subprocess CLI or shared `.dll`s on Windows | **Must be built/sourced strictly WITHOUT `--enable-gpl` and WITHOUT `--enable-nonfree`.** |

### FFmpeg LGPL-Only Build & Usage Rules (Primary Source: `FFmpeg/LICENSE.md`, `ffmpeg.org/legal.html`)

- **Default license:** **LGPL v2.1 or later** (`COPYING.LGPLv2.1`).
- **Flags that break our policy:**
  - `--enable-gpl`: upgrades the entire FFmpeg build to **GPL v2+** (required for `libx264`, `libx265`, `librubberband`, and GPL video filters). **Forbidden.**
  - `--enable-nonfree`: marks the binary **unredistributable** (e.g., some external codecs). **Forbidden.**
  - `--enable-version3` (optional): upgrades LGPL v2.1+ to **LGPL v3** (still LGPL, only needed if linking Apache-2.0 or LGPL-3.0 external libs).
- **Audio filters confirmed LGPL-2.1+ in upstream source headers:**
  - `libavfilter/af_alimiter.c` — LGPL-2.1+ (sample-peak lookahead limiter; supports `limit`, `attack`, `release`, `asc`, `level`, `latency`)
  - `libavfilter/af_loudnorm.c` — LGPL-2.1+ (EBU R128 / ITU-R BS.1770 dual-pass loudness normalizer with true-peak limiting)
  - `libavfilter/f_ebur128.c` — LGPL-2.1+ (ITU-R BS.1770 / EBU R128 metering including `peak=true` dBTP)
  - `libavfilter/af_aresample.c` — LGPL-2.1+ (resampling)
- **Compliance hygiene:** If we invoke FFmpeg for container decoding/encoding (e.g., M4A/AAC/MP3/Opus), **isolate it as an external subprocess** (or dynamically linked LGPL shared libraries from a verified LGPL-only Windows build, e.g., BtbN `lgpl` builds), never statically link it, and include LGPL notices/build provenance.

---

## 5. True-Peak Limiting Options vs. GPL-3.0 `pedalboard`

### Excluded Copyleft Candidates (Verified from Upstream `LICENSE`)

- **`spotify/pedalboard`** — **GPL-3.0** (`https://raw.githubusercontent.com/spotify/pedalboard/master/LICENSE`). **EXCLUDE.**
- **`bogware/damp`** — **AGPL-3.0** (`https://github.com/bogware/damp`). **EXCLUDE.**
- **`ryukau/OfflineLimiter`** — **GPL-2.0** (`https://github.com/ryukau/OfflineLimiter`). **EXCLUDE.**

### Permissive True-Peak Limiting Candidates

1. **Clean-room oversampled lookahead true-peak limiter (`scipy` + `numpy` + `soxr`) — BSD-3 / LGPL-2.1+**
   - **How it works:** 4× oversample with `soxr` (or `scipy.signal.resample_poly` with ITU-R BS.1770-4 FIR), compute stereo-linked peak envelope with lookahead delay + attack/release smoothing (or two-stage fast/slow release to minimize pumping), apply gain reduction at 4× rate, and downsample back to base rate (with a final safety verification pass against 4× true peak).
   - **Pros:** 100% permissive (`BSD-3` / `LGPL-2.1+`), zero C++ toolchain or obscure dependency risk on Windows, deterministic, full control over mastering transparency and ISP (inter-sample peak) ceiling.
   - **Cons:** Requires writing and testing ~100–150 lines of DSP code (and vectorizing or using `scipy.ndimage.maximum_filter1d` / Cython / Rust if speed becomes a bottleneck).

2. **`Sytronik/sf-limiter` (Rust + Python bindings) — MIT**
   - **Repo:** https://github.com/Sytronik/sf-limiter (`LICENSE` = **MIT**).
   - **PyPI:** `sf-limiter==0.2.0`, ships prebuilt `cp311-abi3-win_amd64.whl`.
   - **Capabilities:** Offline stereo-linked lookahead brickwall limiter with ITU-R BS.1770 true-peak detection.
   - **Caveat:** Brand-new single-author project (0 GitHub stars as of check); **ISOLATE / PROTOTYPE ONLY** until audited and benchmarked against our own test suite.

3. **FFmpeg LGPL-only `af_loudnorm` / oversampled `af_alimiter` — LGPL-2.1+**
   - **Source:** `libavfilter/af_loudnorm.c` and `libavfilter/af_alimiter.c` (both **LGPL-2.1+**).
   - **Capabilities:** `loudnorm` performs two-pass linear/dynamic EBU R128 normalization with ITU-R BS.1770 true-peak ceiling; `alimiter` can be wrapped in `aresample=192000,alimiter=...,aresample=48000` for oversampled true-peak limiting.
   - **Caveat:** Subprocess I/O boundary; less fine-grained musical control than an in-process DSP chain, but useful as a verified LGPL reference or fallback.

4. **`pzelasko/cylimiter` (Cython/C++) — Apache-2.0**
   - **Repo:** https://github.com/pzelasko/cylimiter (`LICENSE` = **Apache-2.0**).
   - **Caveats:** Sample-peak streaming limiter (not native true-peak), unmaintained since Feb 2023, and **no Windows wheels on PyPI** (`cylimiter==0.4.2` is sdist-only, requiring MSVC on Windows). **EXCLUDE / LOW PRIORITY.**

5. **C++ building blocks (if we ever add a native C++ extension): `Signalsmith-Audio/dsp` (MIT) & `jiixyj/libebur128` (MIT) & `ai-mastering/phaselimiter` (MIT)**
   - `Signalsmith-Audio/dsp` (`MIT`, 295 stars): header-only C++ DSP primitives (`envelopes.h`, `delay.h`, `filters.h`, `rates.h`) for building a custom C++ limiter.
   - `jiixyj/libebur128` (`MIT`, 511 stars): industry-standard C library for ITU-R BS.1770 / EBU R128 loudness and true-peak metering.
   - `ai-mastering/phaselimiter` (`MIT`, 53 stars): C++ mastering limiter, heavy C++ build tree (not packaged for Windows Python).

---

## 6. Recommendation Matrix (Keep / Exclude / Isolate)

| Library / Component | Exact License | Disposition | Rationale |
| --- | --- | --- | --- |
| `sergree/matchering` | **GPL-3.0** (`GPL-3.0-or-later`) | **EXCLUDE** | Violates permissive-only boundary; cannot bundle, import, or fork. |
| `spotify/pedalboard` | **GPL-3.0** | **EXCLUDE** | Violates permissive-only boundary. |
| `bogware/damp` | **AGPL-3.0** | **EXCLUDE** | Strong copyleft; violates permissive-only boundary. |
| `ryukau/OfflineLimiter` | **GPL-2.0** | **EXCLUDE** | Copyleft; violates permissive-only boundary. |
| `numpy` | **BSD-3-Clause** | **KEEP** | Core array math; official `win_amd64` wheels. |
| `scipy` | **BSD-3-Clause** | **KEEP** | Core IIR/FIR filtering (`sosfilt`), polyphase resampling, clean-room DSP. |
| `soundfile` + bundled `libsndfile` | **BSD-3-Clause** + **LGPL-2.1+** | **KEEP** | Official `win_amd64` wheels with dynamically linked `libsndfile.dll`; clean LGPL boundary. |
| `soxr` (`python-soxr`) | **LGPL-2.1-or-later** | **KEEP** | Official `win_amd64` wheels; fast, high-quality SRC & 4× oversampling. |
| `pyloudnorm` | **MIT** | **KEEP** | ITU-R BS.1770-4 integrated LUFS & LRA; pair with 4× oversampled true-peak check. |
| Clean-room oversampled true-peak limiter (`scipy`/`numpy`/`soxr`) | **BSD-3 / LGPL-2.1+** (our code) | **KEEP (PRIMARY)** | Deterministic, zero-copyleft, zero-compiler-friction on Windows, full mastering control. |
| `csteinmetz1/dasp-pytorch` | **Apache-2.0** | **ISOLATE (OPTIONAL)** | Legally compliant and CPU-deterministic without neural weights, but lacks a limiter, ignores `release_ms` in `compressor`, and adds `torch` weight. Keep optional behind an interface if differentiable optimization is ever desired. |
| **FFmpeg** (LGPL-only build) | **LGPL-2.1+** (no `--enable-gpl`, no `--enable-nonfree`) | **ISOLATE** | Run as an external subprocess with a verified LGPL-only build for broad codec decode/encode (AAC/MP3/Opus) and optional reference metering (`ebur128=peak=true`). |
| `Sytronik/sf-limiter` | **MIT** | **ISOLATE (EVALUATE)** | Ships `win_amd64` Rust wheel with BS.1770 true-peak limiting, but immature (0 stars); benchmark against clean-room limiter before trusting. |
| `resampy` | **ISC** | **EXCLUDE (UNNEEDED)** | Permissive, but `numba` dependency is heavier/slower than `soxr` + `scipy.signal.resample_poly`. |
| `pzelasko/cylimiter` | **Apache-2.0** | **EXCLUDE (UNNEEDED)** | Sample-peak only, stale (2023), no Windows wheels on PyPI. |
