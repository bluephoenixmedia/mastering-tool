# 04 — Define curated Reference Profiles, controls, and Preview Segment selection

Type: grilling
Status: resolved
Door: two-way
Blocked by: 02

## Question

How should the user-facing mastering controls and built-in **Reference Profiles** be defined for MVP?

Specifically:
1. **4 curated Reference Profiles**: What 4 sonic archetypes should ship out of the box (e.g., Transparent/Balanced, Warm/Analog, Punchy/Modern, Bright/Airy), and how should they be represented without bundling copyrighted commercial audio (e.g., target spectral/dynamics/width curves vs. royalty-free/synthetic reference audio)?
2. **Custom reference track upload**: How does a user-supplied reference track override or interact with the curated profiles?
3. **Intensity slider & stereo-image enhancement toggle**: Exact range, defaults, and loudness-matched A/B audition behavior.
4. **30-second Preview Segment**: Automatic selection rule + whether the user can optionally scrub/override the 30-second window.

## Answer

**Door type:** Two-way door

**Decision:**
1. **Reference Profile Representation:** Parametric target descriptors in JSON (target 1/3-octave spectral envelope, target crest factor/LRA, target M/S stereo width). User-uploaded custom reference tracks extract the exact same descriptor schema on the fly — zero bundled audio assets.
2. **4 Built-In Profiles:** Sonic-character archetypes: **Balanced** (default, transparent/neutral), **Warm** (subtle low-mid warmth, smooth top end), **Punchy** (tight low-end, firmer dynamics, modern presence), and **Bright** (airy high-shelf, open upper-mid clarity).
3. **Controls & Auditioning:**
   - Curated profile and **Custom Reference** upload are mutually exclusive (uploading a custom reference switches active profile and re-runs `analyze()`).
   - **Intensity slider:** `0%–100%` (default `70%`) via parameter-delta scaling before final limiting.
   - **A/B Loudness Match toggle:** ON by default during preview auditioning so Original and Mastered play at equal LUFS.
   - **Stereo-Image Enhancement toggle:** OFF by default (opt-in); when ON, applies M/S Side-gain matching clamped to `±3 dB` with `r >= +0.2` mono-correlation guardrail and ~110 Hz Side HPF.
4. **30-Second Preview Segment:** Auto-selected via deterministic $O(N)$ K-weighted sliding-window heuristic (`0.6 * z(mean_short_term_LUFS) + 0.4 * z(local_LRA)`, full track if `< 30 s`), with optional user `start_sec` waveform repositioning.

**Alternatives weighed:** 2 profile representations (parametric JSON descriptors vs. bundled CC0/synthetic WAVs), 2 naming schemes (sonic-character vs. genre-locked), 2 control default models (opt-in stereo + loudness-matched A/B vs. always-on stereo + raw A/B), 2 preview behaviors (auto + user `start_sec` override vs. locked auto window).

`holon: decision alternatives=2`

## Comments
