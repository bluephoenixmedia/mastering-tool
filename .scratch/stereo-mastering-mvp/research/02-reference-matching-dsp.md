# Research 02 — Deterministic Reference-Matching DSP, Intensity Mechanics, and Preview Selection

**Ticket:** `02-reference-matching-and-intensity-dsp.md`  
**Feeds:** One-way door `03` (pipeline architecture) and two-way door `04` (intensity & preview UX)  
**Scope:** Permissive, CPU-only, deterministic stereo mastering DSP grounded in primary specifications, library docs, and peer-reviewed literature.

---

## 1. Spectral / EQ Matching

Reference EQ matching estimates the long-term spectral envelope difference between a target mix $X(\omega)$ and a reference track $R(\omega)$:

$$\Delta G_{\text{dB}}(\omega) = \text{smooth}\!\left(20\log_{10}|R(\omega)| - 20\log_{10}|X(\omega)|\right)$$

To prevent narrow-band comb artifacts or overfitting to musical key/pitch differences, raw FFT magnitude ratios must be smoothed on a perceptual/logarithmic frequency grid (e.g., fractional-octave smoothing or Savitzky–Golay smoothing in log-frequency) and clamped to safe mastering bounds (typically $\pm 6\text{ to }\pm 12\text{ dB}$).

### Option Comparison

| Dimension | Option 1A: Linear-Phase FIR (`firwin2` + `oaconvolve`) | Option 1B: Minimum-Phase FIR (`firwin2` → `minimum_phase` + `oaconvolve`) | Option 1C: Parametric IIR Biquad Fitting (6-band PEQ via `sosfilt` / `dasp-pytorch`) |
| :--- | :--- | :--- | :--- |
| **Mechanism** | Windowed arbitrary-response FIR via `scipy.signal.firwin2` (symmetric impulse response, $N$ taps, typically 1025–4097), applied via overlap-add FFT convolution (`scipy.signal.oaconvolve`) [1, 2]. | Convert symmetric FIR to minimum-phase via homomorphic cepstral reconstruction (`scipy.signal.minimum_phase(..., method='homomorphic', half=False)`), then `oaconvolve` [1, 3, 4]. | Fit 6 cascaded biquads (1 low-shelf, 4 peaking bells, 1 high-shelf) using Bristow-Johnson Audio EQ Cookbook transfer functions [5, 6] via bounded nonlinear least squares (`scipy.optimize.least_squares`) or differentiable `dasp-pytorch` `parametric_eq()` [7, 8], applied causally via `scipy.signal.sosfilt` [9]. |
| **Pre-ringing** | **Present.** Symmetric FIR impulse responses smear energy symmetrically before and after sharp transients; steep low-frequency corrections produce audible pre-echoes on drums/percussion [3]. | **Eliminated.** Minimum-phase concentrates impulse energy as close to $t=0$ as physically possible; all ringing is strictly causal (post-ringing) [3]. | **Eliminated** (causal `sosfilt`). Low-order IIR biquads have natural analog-like causal decay [5, 9]. *(Note: `sosfiltfilt` would re-introduce pre-ringing and square magnitude response [9].)* |
| **Phase coherence** | **Exact linear phase** (constant group delay $(N-1)/2$ samples across all frequencies; zero waveform dispersion) [3]. | **Nonlinear phase** (minimum group delay for a given magnitude response; phase shift scales with slope of $\Delta G_{\text{dB}}(\omega)$) [3]. | **Nonlinear phase** (smooth, low-order minimum-phase shift identical to analog mastering EQs; negligible perceptual coloration at mastering gains $\le \pm 6\text{ dB}$) [5, 6]. |
| **Spectral resolution** | Arbitrary fine-grained curve matching (limited only by $N$ and smoothing). | Matches linear-phase magnitude closely *(pitfall: in SciPy ≥ 1.14, `minimum_phase(..., half=True)` is the default and returns half the taps with the **square-root** magnitude response; must pass `half=False` with `method='homomorphic'` to preserve target magnitude [1])*. | Smooth, macro-tonal broad strokes (6 bands = 18 parameters: $f_0, G, Q$ per band). Cannot overfit narrow resonances by construction [6, 7]. |
| **CPU latency & speed** | Fast offline convolution via `oaconvolve` ($O(M \log N)$) [2]; requires $(N-1)/2$ sample delay compensation. | Same fast `oaconvolve` throughput; near-zero group delay. | **Fastest DSP render** ($O(M)$ with 6 biquads in `sosfilt`, typically <20 ms for a 30 s stereo clip on CPU); fitting 18 parameters against a smoothed log-spaced magnitude grid takes <50 ms via `least_squares`. |
| **Intensity scalability** | Must recompute FIR taps when $\Delta G_{\text{dB}}(\omega)$ scales. | Must recompute FIR + cepstral minimum-phase transform when $\Delta G_{\text{dB}}(\omega)$ scales. | **Trivial & exact:** multiply each band's `dBgain` by $\alpha \in [0, 1]$ and recompute 6 biquad coefficient rows (`sos`) in microseconds [5]. |

### Engineering Trade-off Summary
- **Parametric 6-band IIR (`sosfilt`)** is the strongest baseline for deterministic, artifact-free mastering: zero pre-ringing, inherent regularization against comb-like overfitting, trivial parameter-delta scaling, and negligible CPU cost.
- **Minimum-phase FIR (`firwin2` + `minimum_phase(half=False)`)** is the right choice if higher spectral fidelity than 6 bands is required without linear-phase pre-ringing; avoid linear-phase FIR for steep bass/sub corrections due to transient pre-ringing [3].

---

## 2. Dynamics & Stereo Width Matching

### 2.1 Deterministic Loudness & Crest-Factor Dynamics Matching
Black-box neural compressors risk unpredictable pumping and coloration. A deterministic mastering bus compressor follows the canonical feed-forward architecture analyzed by **Giannoulis, Massberg & Reiss (JAES 2012)** [10]:

1. **Measurement:**
   - **Integrated Loudness ($L_I$)** via ITU-R BS.1770-4 K-weighting + 400 ms gating (75% overlap, −70 LKFS absolute gate, −10 LU relative gate) using `pyloudnorm` [11, 12].
   - **Macro-dynamic spread (LRA)** via **EBU Tech 3342**: 3 s sliding short-term loudness windows (≥10 Hz hop), −70 LUFS absolute gate, −20 LU relative gate, $\text{LRA} = P_{95} - P_{10}$ [13].
   - **Crest Factor ($\text{CF}$)** over active frames: $\text{CF}_{\text{dB}} = L_{\text{peak}} - L_{\text{RMS}}$ (or Peak-to-Loudness Ratio, $\text{PLR} = L_{\text{TP}} - L_I$).
2. **Deterministic Parameter Mapping:**
   - Only compress when the target mix is more dynamic than the reference ($\Delta \text{CF} = \text{CF}_{\text{target}} - \text{CF}_{\text{ref}} > 0$). Do not apply upward expansion to over-compressed inputs (avoids pumping/noise-floor lift).
   - Map $\Delta \text{CF}$ linearly into conservative mastering bounds: e.g., ratio $R \in [1.1, 2.5]$, soft knee width $W \in [3, 6]\text{ dB}$, threshold placed relative to target RMS/short-term loudness, and fixed mastering time constants ($\tau_{\text{attack}} \in [10, 30]\text{ ms}$, $\tau_{\text{release}} \in [80, 200]\text{ ms}$).
3. **Topology (Giannoulis et al. 2012 [10]):**
   - Use a **feed-forward** topology (inherently stable and predictable).
   - Place the **smoothed level detector in the log (dB) domain *after* the static gain computer** (eliminates attack lag and simplifies soft-knee computation).
   - Link stereo channels via $\max(|L|, |R|)$ or $\sqrt{(L^2 + R^2)/2}$ in the sidechain so gain reduction never shifts the stereo image.
   - *CPU implementation note:* `dasp-pytorch` provides an Apache 2.0 `compressor()` [8], but PyTorch overhead is unnecessary for deterministic non-differentiable inference; a pure NumPy/SciPy (or compiled C/Numba) log-domain envelope loop is lighter and faster on CPU.

### 2.2 Deterministic Mid/Side Stereo Width Matching
Encode stereo $(L, R)$ into Mid/Side:

$$M = \frac{L + R}{\sqrt{2}}, \qquad S = \frac{L - R}{\sqrt{2}}$$

(or $0.5(L \pm R)$ with inverse $L = M + S, R = M - S$; the $\frac{1}{\sqrt{2}}$ form is orthonormal and preserves total energy).

1. **Metrics:**
   - **Width ratio:** $W_{\text{dB}} = 20\log_{10}\!\left(\frac{\text{RMS}(S) + \epsilon}{\text{RMS}(M) + \epsilon}\right)$ measured over active (gated) segments.
   - **Stereo phase correlation:** $r = \frac{\sum L[n]R[n]}{\sqrt{\sum L[n]^2 \sum R[n]^2}} \in [-1, +1]$.
2. **Matching & Guardrails:**
   - Compute $\Delta W_{\text{dB}} = \text{clip}(W_{\text{ref}} - W_{\text{target}}, -3\text{ dB}, +3\text{ dB})$ and scale $S' = 10^{\Delta W_{\text{dB}}/20} S$ (optionally re-normalizing $M, S$ energy to preserve overall loudness, as in `dasp-pytorch`'s `stereo_widener()` [8]).
   - **Mono-compatibility guardrail:** If $r < +0.2$ (or if widening pushes $r$ below $+0.1$), attenuate or clamp widening to prevent phase cancellation when summed to mono.
   - **Sub-bass mono stability:** Apply a 2nd-order Butterworth high-pass filter (`scipy.signal.sosfilt`) at ~100–120 Hz to the Side channel *delta* (or keep sub-bass un-widened) so low-frequency energy remains centered and mono-compatible.

---

## 3. True-Peak Limiting & Loudness Normalization

### 3.1 Why 4× Oversampled True-Peak Measurement Is Required
**Nielsen & Lund (AES 23rd Conf., 2003)** [14] proved that discrete sample peaks $\le 0\text{ dBFS}$ routinely reconstruct to continuous-time **Inter-Sample Peaks (ISPs)** exceeding $0\text{ dBFS}$ inside D/A converter interpolation filters and lossy streaming codecs (AAC/MP3/Opus), causing audible clipping distortion.

**ITU-R BS.1770-4 Annex 2** [11] specifies normative true-peak measurement at 48 kHz base rate via:
- **4× oversampling** (to 192 kHz) using a **48-tap polyphase interpolating FIR filter** structured as **4 sub-phases of 12 taps each** ($L=4, K=12$).
- Taking the maximum absolute value across all interpolated samples and expressing in $\text{dBTP} = 20\log_{10}(\max |x_{\text{4x}}|)$.

> **Critical Library Gap (`pyloudnorm`):** Per the `pyloudnorm` AES 2021 paper and GitHub repository [12], `pyloudnorm` implements ITU-R BS.1770-4 Annex 1 integrated loudness (`Meter.integrated_loudness`) and sample-peak normalization (`pyln.normalize.peak`), **not** Annex 2 4× oversampled true-peak measurement. The pipeline must implement true-peak measurement directly—either using the exact 48-tap ITU-R BS.1770-4 Annex 2 polyphase coefficients or `scipy.signal.resample_poly(x, up=4, down=1)` [15] (which uses a Kaiser-windowed FIR low-pass polyphase filter and closely approximates Annex 2 within ~0.1 dB).

### 3.2 Lookahead Brickwall True-Peak Limiter
Following **Giannoulis, Massberg & Reiss (JAES 2012)** [10]:
1. **Oversampled sidechain detection:** Upsample the audio by 4× (polyphase FIR) to detect inter-sample peaks, compute the per-sample required gain reduction $g_{\text{req}}[n] = \min\!\left(1,\; \frac{C_{\text{lin}}}{\max_{k \in [0, 3]} |x_{\text{4x}}[4n+k]|}\right)$ where $C_{\text{lin}} = 10^{\text{ceiling}_{\text{dBTP}}/20}$.
2. **Lookahead delay ($T_{\text{la}}$):** Delay the main audio path by $T_{\text{la}} \in [1.5, 5.0]\text{ ms}$ (e.g., 72–240 samples at 48 kHz).
3. **Sliding-window minimum + smooth attack/release:** Compute a sliding-window minimum of $g_{\text{req}}[n]$ over length $T_{\text{la}}$ and convolve/smooth the attack over $T_{\text{la}}$ (e.g., Hann or linear ramp) so gain smoothly reaches full attenuation *exactly* when the transient arrives, followed by a smooth exponential release ($\tau_{\text{rel}} \in [50, 150]\text{ ms}$).
4. **Hard safety verification:** After limiting at base rate, re-measure 4× true peak; because smooth gain modulation can slightly shift band-limited peaks, a small headroom margin (e.g., target ceiling $-0.1\text{ dB}$ internally) guarantees strict compliance with **−1.0 dBTP** or **−2.0 dBTP** per **AES TD1008** [16].

### 3.3 Closed-Loop Normalization to −14 / −16 LUFS & −1 / −2 dBTP
Per **AES TD1008** [16], streaming delivery typically targets **−14 LUFS / −1 dBTP** (standard consumer streaming) or **−16 LUFS / −2 dBTP** (dynamic music/podcast/lossy-codec-safe headroom). Because brickwall limiting reduces integrated loudness whenever peaks are shaved, a single-pass gain + limiter step will undershoot the target LUFS.
- **Solution (2–3 iteration closed loop):**
  1. Measure current integrated loudness $L_I^{(0)}$ via `pyloudnorm`.
  2. Apply makeup gain $\Delta G = L_{\text{target}} - L_I^{(k)}$ and run the lookahead true-peak limiter at ceiling $C_{\text{dBTP}}$.
  3. Re-measure $L_I^{(k+1)}$; if $|L_{\text{target}} - L_I^{(k+1)}| > 0.1\text{ LU}$ and peak-to-loudness headroom allows (guard against excessive >6–8 dB limiting), repeat up to 3 iterations.

---

## 4. Intensity Slider Mechanics (0% Bypass → 100% Full Match)

### Option Comparison

| Dimension | Option 4A: Dry/Wet Parallel Blend ($y = (1-\alpha)x_{\text{dry}} + \alpha x_{\text{wet}}$) | Option 4B: Parameter-Delta Scaling ($\theta(\alpha) = \theta_{\text{bypass}} + \alpha \Delta\theta$) |
| :--- | :--- | :--- |
| **Phase cancellation / comb filtering** | **Severe risk.** For any minimum-phase EQ (IIR biquads or minimum-phase FIR), the wet path has frequency-dependent phase shift $\phi(\omega) \neq 0$. The blended transfer function is $H_{\text{blend}}(\omega) = (1-\alpha) + \alpha |H_{\text{wet}}(\omega)| e^{j\phi(\omega)}$. Wherever $\phi(\omega)$ approaches $\pm\pi$ (or even $\pm 90^\circ$), destructive interference creates deep unintended notches and non-monotonic magnitude response [3, 5]. Even with linear-phase EQ, sample-accurate delay compensation is mandatory. | **Zero phase cancellation.** Signal passes through a single series chain; no dry/wet summation occurs. Frequency response scales smoothly and monotonically from 0 dB flat ($\alpha=0$) to full match ($\alpha=1$). |
| **Dynamics & ceiling integrity** | **Breaks true-peak ceiling.** Summing an uncompressed dry signal with a limited wet signal produces peaks exceeding the limiter ceiling (requires a second post-blend limiter, altering the sound). Parallel compression changes the transfer curve nonlinearly (upward-compression bias) rather than scaling compression intensity smoothly. | **Preserves ceiling & monotonic feel.** Interpolate EQ band gains ($\alpha \cdot \Delta G_{\text{dB}}$), compressor ratio ($1 + \alpha(R_{\text{match}} - 1)$) / threshold delta, and Side-channel width delta ($\alpha \cdot \Delta W_{\text{dB}}$) *before* the final loudness/true-peak limiter stage. |
| **Loudness-matched A/B fairness** | Loudness shifts non-linearly across $\alpha$ due to phase interaction and dry/wet crest-factor differences; requires post-blend loudness normalization anyway. | **Clean & deterministic.** Run the same closed-loop loudness normalization (or match Preview Segment LUFS to the dry segment's LUFS during A/B auditioning) at every $\alpha$, eliminating the "louder sounds better" perceptual bias (consistent with ITU-R BS.1116 / BS.1534 loudness alignment). |
| **Compute latency on slider drag** | Instant (<5 ms linear mix) once wet track is pre-rendered. | Requires re-rendering the DSP chain on slider release/debounce. On a **30-second Preview Segment** using 6-band `sosfilt` + fast compressor + lookahead limiter, full CPU re-render is ~150–400 ms—fast enough for interactive auditioning without parallel-phase artifacts. |

**Recommendation:** Use **Option 4B (Parameter-Delta Scaling)** for all mastering stages (EQ, dynamics, M/S width), paired with loudness-matched A/B playback (matching the processed Preview Segment's integrated LUFS to either the dry Preview Segment's LUFS for "matched A/B" or the target streaming LUFS for "delivery audition").

---

## 5. 30-Second High-Dynamic-Range Preview Segment Selection

To let users audition mastering intensity on a representative, musically active section (chorus or verse→chorus transition) rather than a quiet intro or static fade-out, use a fast, deterministic sliding-window heuristic grounded in **ITU-R BS.1770-4** [11] and **EBU Tech 3342** [13]:

### Algorithm
1. **Short-circuit:** If track duration $T \le 30\text{ s}$, return `[0.0, T]`.
2. **K-weighted Loudness Envelope:**
   - Apply the ITU-R BS.1770-4 K-weighting filter (2 cascaded biquads via `scipy.signal.sosfilt`: high-shelf pre-filter + RLB high-pass [11, 12]).
   - Compute frame mean-square energy at 100 ms hop ($10\text{ Hz}$).
   - Compute the **3-second sliding short-term loudness** $S[k]$ (in LUFS) per EBU Tech 3342 [13] and **400 ms momentary loudness** $M[k]$ per BS.1770-4 [11] using $O(N)$ prefix sums.
3. **Sliding 30 s Window Scoring** (window length $W = 300$ frames at 10 Hz, hop = 5 frames = 0.5 s):
   - Discard candidate windows whose mean active loudness falls below the track's absolute gate ($-70\text{ LUFS}$) or $>15\text{ LU}$ below the track's peak short-term loudness.
   - For each surviving window $w$:
     - **Energy / Climax score** $E(w)$: mean short-term loudness $\overline{S}_w$ (favors loud chorus/drop over quiet intro/outro).
     - **Dynamic-Range / Transition score** $D(w)$: local Loudness Range $\text{LRA}_w = P_{95}(S_w) - P_{10}(S_w)$ (or standard deviation $\sigma(S_w)$) combined with local crest/momentary variance $\sigma(M_w)$ (favors sections containing both punchy transients and macro-dynamic contrast, e.g., a verse→chorus lift, rather than a flat brickwalled section).
   - Z-score normalize $E(w)$ and $D(w)$ across all surviving windows and select:
     $$w^* = \arg\max_w \left( 0.6 \cdot z(E(w)) + 0.4 \cdot z(D(w)) \right)$$
   - **Deterministic tie-breaking:** Select the earliest timestamp on exact ties; snap start/end to integer sample boundaries.
4. **Performance:** Entirely $O(N)$ after K-weighting `sosfilt`; runs in **<50 ms on CPU** for a 4-minute 48 kHz stereo track, is 100% deterministic, and requires no ML models or beat-tracking dependencies.

---

## Primary Sources & References

1. **SciPy Official Documentation — `scipy.signal.minimum_phase` & `scipy.signal.firwin2`:**  
   - https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.minimum_phase.html (covers `method='homomorphic'` vs `'hilbert'`, and `half=True` vs `half=False` added in SciPy 1.14.0).  
   - https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.firwin2.html
2. **SciPy Official Documentation — `scipy.signal.oaconvolve`:**  
   - https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.oaconvolve.html (overlap-add FFT convolution for long signals with shorter FIR kernels).
3. **Julius O. Smith III (CCRMA, Stanford University):**  
   - *Introduction to Digital Filters with Audio Applications* & *Spectral Audio Signal Processing*, https://ccrma.stanford.edu/~jos/ (minimum-phase vs. linear-phase filters, pre-ringing on transients, cepstral minimum-phase conversion).
4. **Oppenheim, A. V. & Schafer, R. W.:** *Discrete-Time Signal Processing* (homomorphic/cepstral minimum-phase factorization referenced by `scipy.signal.minimum_phase`).
5. **Robert Bristow-Johnson:** *Cookbook Formulae for Audio EQ Biquad Filter Coefficients* (Audio EQ Cookbook, W3C Audio Working Group / musicdsp), bilinear-transform biquad transfer functions for `peakingEQ`, `lowShelf`, `highShelf`.
6. **Välimäki, V. & Reiss, J. D. (2016):** *"All About Audio Equalization: Solutions and Frontiers,"* *Applied Sciences*, 6(5), 129 (comprehensive review of digital EQ structures and parametric EQ matching).
7. **Steinmetz, C. J., Bryan, N. J., & Reiss, J. D. (2022):** *"Style Transfer of Audio Effects with Differentiable Signal Processing,"* *Journal of the Audio Engineering Society (JAES)*, Vol. 70, No. 9, pp. 708–721 (6-band parametric EQ: low-shelf + 4 peaking + high-shelf, plus single-band compressor).
8. **`dasp-pytorch` Official Repository (Apache 2.0):**  
   - https://github.com/csteinmetz1/dasp-pytorch (functional differentiable `parametric_eq`, `compressor`, `stereo_widener`).
9. **SciPy Official Documentation — `scipy.signal.sosfilt` & `scipy.signal.sosfiltfilt`:**  
   - https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html  
   - https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfiltfilt.html
10. **Giannoulis, D., Massberg, M., & Reiss, J. D. (2012):** *"Digital Dynamic Range Compressor Design—A Tutorial and Analysis,"* *Journal of the Audio Engineering Society (JAES)*, Vol. 60, No. 6, pp. 399–408 (feed-forward topology, log-domain detector after gain computer, soft knee, lookahead limiting).
11. **ITU-R Recommendation BS.1770-4 (2015):** *"Algorithms to measure audio programme loudness and true-peak audio level,"* International Telecommunication Union, https://www.itu.int/rec/R-REC-BS.1770/ (Annex 1: K-weighting & 400 ms gating; Annex 2: 4× oversampling 48-tap polyphase FIR true-peak measurement).
12. **Steinmetz, C. J. & Reiss, J. D. (2021):** *"pyloudnorm: A simple yet flexible loudness meter in Python,"* *150th AES Convention*, Paper 10483; GitHub: https://github.com/csteinmetz1/pyloudnorm.
13. **EBU Tech 3342:** *"Loudness Range: A Measure to Supplement EBU R 128 Loudness Normalisation,"* European Broadcasting Union (3 s sliding short-term loudness, −70 LUFS / −20 LU gating, 95th − 10th percentile LRA).
14. **Nielsen, S. H. & Lund, T. (2003):** *"Overload in Signal Conversion,"* *23rd AES International Conference*, Copenhagen, May 2003 (inter-sample peaks and D/A reconstruction overload).
15. **SciPy Official Documentation — `scipy.signal.resample_poly`:**  
    - https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.resample_poly.html
16. **AES Technical Document TD1008:** *"Recommendations for Loudness of Internet Audio Streaming and On-Demand Distribution,"* Audio Engineering Society (−14 / −16 LUFS and −1 / −2 dBTP streaming guidelines).
