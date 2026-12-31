"""Parametric JSON Reference Profile descriptors and audio feature extraction."""

from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal

THIRD_OCTAVE_FREQS: tuple[float, ...] = (
    31.5, 40.0, 50.0, 63.0, 80.0, 100.0, 125.0, 160.0, 200.0, 250.0, 315.0,
    400.0, 500.0, 630.0, 800.0, 1000.0, 1250.0, 1600.0, 2000.0, 2500.0,
    3150.0, 4000.0, 5000.0, 6300.0, 8000.0, 10000.0, 12500.0, 16000.0,
)
_THIRD_OCTAVE_ARRAY = np.array(THIRD_OCTAVE_FREQS, dtype=np.float64)
_BUILTINS_PATH = Path(__file__).with_name("builtins.json")


@dataclasses.dataclass(frozen=True)
class ReferenceProfile:
    """Parametric tonal, dynamic, stereo, and voicing target descriptor."""

    id: str
    name: str
    description: str
    spectral_shape_db: tuple[float, ...]
    target_crest_db: float
    target_side_ratio_db: float
    # Musical voicing & character (zeros/neutral defaults for custom references)
    eq_voicing_db: tuple[float, ...] = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    match_strength: float = 0.55
    comp_attack_ms: float = 22.0
    comp_release_ms: float = 130.0
    warmth_drive: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "spectral_shape_db": list(self.spectral_shape_db),
            "target_crest_db": self.target_crest_db,
            "target_side_ratio_db": self.target_side_ratio_db,
            "eq_voicing_db": list(self.eq_voicing_db),
            "match_strength": self.match_strength,
            "comp_attack_ms": self.comp_attack_ms,
            "comp_release_ms": self.comp_release_ms,
            "warmth_drive": self.warmth_drive,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ReferenceProfile:
        voicing = data.get("eq_voicing_db", (0.0, 0.0, 0.0, 0.0, 0.0, 0.0))
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            description=str(data.get("description", "")),
            spectral_shape_db=tuple(float(v) for v in data["spectral_shape_db"]),
            target_crest_db=float(data["target_crest_db"]),
            target_side_ratio_db=float(data["target_side_ratio_db"]),
            eq_voicing_db=tuple(float(v) for v in voicing),
            match_strength=float(data.get("match_strength", 0.55)),
            comp_attack_ms=float(data.get("comp_attack_ms", 22.0)),
            comp_release_ms=float(data.get("comp_release_ms", 130.0)),
            warmth_drive=float(data.get("warmth_drive", 0.0)),
        )


def measure_spectral_envelope_db(audio: np.ndarray, sample_rate: int) -> np.ndarray:
    """Compute zero-mean integrated 1/3-octave band power (pink-flat RTA) in dB.

    Integrates Welch PSD across each 1/3-octave band (`sum(psd) * df`) so pink
    noise measures flat (0 dB across bands), matching real mastering RTA meters.
    """
    mono = 0.5 * (audio[:, 0] + audio[:, 1])
    nperseg = min(16384, len(mono))
    freqs, psd = signal.welch(mono, fs=sample_rate, nperseg=nperseg, window="hann")
    df = float(freqs[1] - freqs[0]) if len(freqs) > 1 else 1.0

    band_db = np.zeros(len(_THIRD_OCTAVE_ARRAY), dtype=np.float64)
    half_bw = 2.0 ** (1.0 / 6.0)
    for idx, fc in enumerate(_THIRD_OCTAVE_ARRAY):
        lo = fc / half_bw
        hi = fc * half_bw
        mask = (freqs >= lo) & (freqs <= hi)
        if np.any(mask):
            power = float(np.sum(psd[mask]) * df)
        else:
            # Fallback for very low bins if nperseg is small
            nearest = int(np.argmin(np.abs(freqs - fc)))
            power = float(psd[nearest] * (hi - lo))
        band_db[idx] = 10.0 * math.log10(max(power, 1e-12))

    band_db -= float(np.mean(band_db))
    return band_db


def extract_reference_profile(
    audio: np.ndarray,
    sample_rate: int,
    name: str = "Custom Reference",
) -> ReferenceProfile:
    """Extract a ReferenceProfile descriptor directly from a stereo audio array."""
    band_db = measure_spectral_envelope_db(audio, sample_rate)

    rms = float(np.sqrt(np.mean(audio ** 2)))
    peak = float(np.max(np.abs(audio)))
    crest_db = 20.0 * math.log10(max(peak, 1e-12) / max(rms, 1e-12))

    inv_s2 = 1.0 / math.sqrt(2.0)
    mid = (audio[:, 0] + audio[:, 1]) * inv_s2
    side = (audio[:, 0] - audio[:, 1]) * inv_s2
    rms_m = float(np.sqrt(np.mean(mid ** 2)))
    rms_s = float(np.sqrt(np.mean(side ** 2)))
    side_ratio_db = 20.0 * math.log10(max(rms_s, 1e-12) / max(rms_m, 1e-12))

    return ReferenceProfile(
        id="custom",
        name=name,
        description="Extracted from user-supplied custom reference track.",
        spectral_shape_db=tuple(float(v) for v in band_db),
        target_crest_db=float(crest_db),
        target_side_ratio_db=float(side_ratio_db),
        match_strength=0.75,
    )


def _load_builtins() -> dict[str, ReferenceProfile]:
    raw = json.loads(_BUILTINS_PATH.read_text(encoding="utf-8"))
    profiles: dict[str, ReferenceProfile] = {}
    for item in raw:
        arr = np.array(item["spectral_shape_db"], dtype=np.float64)
        arr -= float(np.mean(arr))
        item = {**item, "spectral_shape_db": arr.tolist()}
        prof = ReferenceProfile.from_dict(item)
        profiles[prof.id] = prof
    return profiles


_BUILTIN_PROFILES: dict[str, ReferenceProfile] | None = None


def list_builtin_profiles() -> list[ReferenceProfile]:
    """Return the 4 curated built-in Reference Profiles in canonical order."""
    global _BUILTIN_PROFILES
    if _BUILTIN_PROFILES is None:
        _BUILTIN_PROFILES = _load_builtins()
    return list(_BUILTIN_PROFILES.values())


def get_builtin_profile(profile_id: str) -> ReferenceProfile:
    """Fetch a built-in Reference Profile by id ('balanced', 'warm', 'punchy', 'bright')."""
    global _BUILTIN_PROFILES
    if _BUILTIN_PROFILES is None:
        _BUILTIN_PROFILES = _load_builtins()
    key = profile_id.strip().lower()
    if key not in _BUILTIN_PROFILES:
        raise KeyError(f"Unknown built-in Reference Profile: '{profile_id}'")
    return _BUILTIN_PROFILES[key]
