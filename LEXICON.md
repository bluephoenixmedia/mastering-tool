# Stereo Mastering

Local automated stereo audio mastering pipeline and web interface for reference-based tonal, dynamic, and loudness processing.

## Language

**Mastering Job**:
An asynchronous processing request that transforms a single input stereo track into a preview or final master using a chosen profile, controls, and platform target.
_Avoid_: Task, run, render request

**Mastering Plan**:
The serializable, inspectable set of tonal, dynamic, and stereo parameters (6-band parametric EQ, bus compressor settings, M/S width delta, and measured acoustic descriptors) produced by analysis and consumed by rendering.
_Avoid_: Preset config, DSP state, recipe, filter chain

**Reference Profile**:
A curated sonic aesthetic (e.g., 4 built-in presets) or user-supplied reference track whose tonal, dynamic, and stereo characteristics guide deterministic matching.
_Avoid_: Style, vibe, preset pack, filter

**Preview Segment**:
An automatically selected 30-second high-dynamic-range excerpt of the input track used for low-latency A/B auditioning before full-track export.
_Avoid_: Clip, sample, snippet

**Platform Target**:
A destination loudness and true-peak specification (integrated LUFS and dBTP ceiling, such as Spotify/SoundCloud −14 LUFS or Apple Music −16 LUFS) enforced at final limiting.
_Avoid_: Loudness preset, export profile, volume level

**QA Gate**:
The mandatory post-render verification pass checking container integrity, duration parity, and re-measured ITU-R BS.1770 LUFS/dBTP compliance before a Mastering Job is marked complete.
_Avoid_: Sanity check, post-check, validation step
