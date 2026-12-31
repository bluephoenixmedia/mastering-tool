"""Domain types for MasteringPlan, MasteringControls, PlatformTarget, and RenderResult."""

from __future__ import annotations

import dataclasses
from typing import Any, Literal

import numpy as np


@dataclasses.dataclass(frozen=True)
class EQBand:
    """Single biquad band in the 6-band parametric IIR EQ."""

    kind: Literal["low_shelf", "peak", "high_shelf"]
    freq_hz: float
    q: float
    gain_db: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "freq_hz": self.freq_hz,
            "q": self.q,
            "gain_db": self.gain_db,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EQBand:
        return cls(
            kind=str(data["kind"]),
            freq_hz=float(data["freq_hz"]),
            q=float(data["q"]),
            gain_db=float(data["gain_db"]),
        )


@dataclasses.dataclass(frozen=True)
class MasteringPlan:
    """Serializable, inspectable set of tonal, dynamic, and stereo parameters."""

    profile_id: str
    profile_name: str
    eq_bands: tuple[EQBand, ...]
    comp_threshold_db: float
    comp_ratio: float
    comp_attack_ms: float
    comp_release_ms: float
    comp_knee_db: float
    side_gain_delta_db: float
    warmth_drive: float
    input_lufs: float | None
    input_crest_db: float
    input_side_ratio_db: float
    input_correlation: float
    input_spectrum_db: tuple[float, ...] = ()
    reference_spectrum_db: tuple[float, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "profile_id": self.profile_id,
            "profile_name": self.profile_name,
            "eq_bands": [b.to_dict() for b in self.eq_bands],
            "comp_threshold_db": self.comp_threshold_db,
            "comp_ratio": self.comp_ratio,
            "comp_attack_ms": self.comp_attack_ms,
            "comp_release_ms": self.comp_release_ms,
            "comp_knee_db": self.comp_knee_db,
            "side_gain_delta_db": self.side_gain_delta_db,
            "warmth_drive": self.warmth_drive,
            "input_lufs": self.input_lufs,
            "input_crest_db": self.input_crest_db,
            "input_side_ratio_db": self.input_side_ratio_db,
            "input_correlation": self.input_correlation,
            "input_spectrum_db": list(self.input_spectrum_db),
            "reference_spectrum_db": list(self.reference_spectrum_db),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MasteringPlan:
        return cls(
            profile_id=str(data["profile_id"]),
            profile_name=str(data["profile_name"]),
            eq_bands=tuple(EQBand.from_dict(b) for b in data["eq_bands"]),
            comp_threshold_db=float(data["comp_threshold_db"]),
            comp_ratio=float(data["comp_ratio"]),
            comp_attack_ms=float(data["comp_attack_ms"]),
            comp_release_ms=float(data["comp_release_ms"]),
            comp_knee_db=float(data["comp_knee_db"]),
            side_gain_delta_db=float(data["side_gain_delta_db"]),
            warmth_drive=float(data.get("warmth_drive", 0.0)),
            input_lufs=None if data["input_lufs"] is None else float(data["input_lufs"]),
            input_crest_db=float(data["input_crest_db"]),
            input_side_ratio_db=float(data["input_side_ratio_db"]),
            input_correlation=float(data["input_correlation"]),
            input_spectrum_db=tuple(float(v) for v in data.get("input_spectrum_db", ())),
            reference_spectrum_db=tuple(float(v) for v in data.get("reference_spectrum_db", ())),
        )


@dataclasses.dataclass(frozen=True)
class MasteringControls:
    """User-facing rendering controls applied on top of a MasteringPlan."""

    intensity: float = 0.7
    stereo_enhance: bool = False
    profile_enabled: bool = True
    target_enabled: bool = True


@dataclasses.dataclass(frozen=True)
class PlatformTarget:
    """Destination loudness (LUFS) and true-peak (dBTP) specification."""

    id: str
    name: str
    target_lufs: float
    target_dbtp: float

    @classmethod
    def custom(cls, target_lufs: float, target_dbtp: float | None = None) -> PlatformTarget:
        """Create a custom PlatformTarget with automatic -2.0 dBTP guard above -14.0 LUFS."""
        clamped_lufs = float(np.clip(target_lufs, -20.0, -8.0))
        auto_ceiling = -2.0 if clamped_lufs > -14.0 else -1.0
        effective_ceiling = auto_ceiling if target_dbtp is None else min(float(target_dbtp), auto_ceiling)
        return cls(
            id="custom",
            name="Custom",
            target_lufs=clamped_lufs,
            target_dbtp=effective_ceiling,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "target_lufs": self.target_lufs,
            "target_dbtp": self.target_dbtp,
        }


_BUILTIN_TARGETS: dict[str, PlatformTarget] = {
    "spotify": PlatformTarget("spotify", "Spotify / SoundCloud / YouTube", -14.0, -1.0),
    "apple_music": PlatformTarget("apple_music", "Apple Music", -16.0, -1.0),
    "club": PlatformTarget("club", "Club / Loud", -11.0, -2.0),
}


def list_platform_targets() -> list[PlatformTarget]:
    """Return built-in Platform Target presets."""
    return list(_BUILTIN_TARGETS.values())


def get_platform_target(target_id: str) -> PlatformTarget:
    """Fetch a built-in Platform Target preset by id."""
    key = target_id.strip().lower()
    if key not in _BUILTIN_TARGETS:
        raise KeyError(f"Unknown Platform Target: '{target_id}'")
    return _BUILTIN_TARGETS[key]


@dataclasses.dataclass(frozen=True)
class RenderResult:
    """Output stereo audio and post-render loudness/true-peak measurements."""

    audio: np.ndarray
    sample_rate: int
    output_lufs: float
    output_dbtp: float
