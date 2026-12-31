import React from "react";
import type { PlatformTargetInfo, ReferenceProfileInfo } from "../api/client";
import { effectiveTruePeakCeiling, type StudioControlsState } from "../state/controls";

interface MasteringControlsPanelProps {
  profiles: ReferenceProfileInfo[];
  targets: PlatformTargetInfo[];
  controls: StudioControlsState;
  hasCustomReference: boolean;
  renderingPreview: boolean;
  onToggleProfileEnabled: (enabled: boolean) => void;
  onToggleTargetEnabled: (enabled: boolean) => void;
  onSelectProfile: (profileId: string) => void;
  onUploadCustomReference: (file: File) => void;
  onChangeIntensity: (intensity: number) => void;
  onToggleStereoEnhance: (enabled: boolean) => void;
  onSelectTargetPreset: (target: PlatformTargetInfo) => void;
  onChangeCustomLufs: (lufs: number) => void;
}

export const MasteringControlsPanel: React.FC<MasteringControlsPanelProps> = ({
  profiles,
  targets,
  controls,
  hasCustomReference,
  renderingPreview,
  onToggleProfileEnabled,
  onToggleTargetEnabled,
  onSelectProfile,
  onUploadCustomReference,
  onChangeIntensity,
  onToggleStereoEnhance,
  onSelectTargetPreset,
  onChangeCustomLufs,
}) => {
  const autoGuardActive = controls.targetEnabled && controls.targetLufs > -14.0;
  const displayedDbtp = effectiveTruePeakCeiling(controls.targetLufs);

  return (
    <section className="panel-grid">
      <div className={`card ${!controls.profileEnabled ? "card-bypassed" : ""}`}>
        <div className="card-header">
          <h2>Reference Profile</h2>
          <div className="header-right">
            {renderingPreview && <span className="pill-subtle">Updating…</span>}
            <label className="section-toggle">
              <input
                type="checkbox"
                checked={controls.profileEnabled}
                onChange={(e) => onToggleProfileEnabled(e.target.checked)}
              />
              <span>{controls.profileEnabled ? "ON" : "OFF"}</span>
            </label>
          </div>
        </div>

        <div className={`section-body ${!controls.profileEnabled ? "disabled-block" : ""}`}>
          <div className="profile-grid">
            {profiles.map((p) => (
              <button
                key={p.id}
                type="button"
                disabled={!controls.profileEnabled}
                className={`profile-card ${controls.profileId === p.id ? "selected" : ""}`}
                onClick={() => onSelectProfile(p.id)}
              >
                <strong>{p.name}</strong>
                <span>{p.description}</span>
              </button>
            ))}
          </div>
          <div className="custom-ref-row">
            <label
              className={`btn ${controls.profileId === "custom" ? "active" : ""} ${!controls.profileEnabled ? "disabled-label" : ""}`}
            >
              <input
                type="file"
                disabled={!controls.profileEnabled}
                accept=".wav,.flac,.aiff,.aif,.ogg,.opus,.mp3,.m4a,.aac"
                style={{ display: "none" }}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) onUploadCustomReference(f);
                }}
              />
              {hasCustomReference
                ? "Replace Custom Reference Track"
                : "Upload Custom Reference Track"}
            </label>
            {hasCustomReference && controls.profileId !== "custom" && (
              <button
                type="button"
                className="btn"
                disabled={!controls.profileEnabled}
                onClick={() => onSelectProfile("custom")}
              >
                Use Uploaded Reference
              </button>
            )}
          </div>
        </div>
      </div>

      <div className={`card ${!controls.targetEnabled ? "card-bypassed" : ""}`}>
        <div className="card-header">
          <h2>Processing & Platform Target</h2>
          <label className="section-toggle">
            <input
              type="checkbox"
              checked={controls.targetEnabled}
              onChange={(e) => onToggleTargetEnabled(e.target.checked)}
            />
            <span>{controls.targetEnabled ? "ON" : "OFF"}</span>
          </label>
        </div>

        <div className="control-row">
          <div className="control-label">
            <label htmlFor="intensity-slider">Intensity</label>
            <span className="mono">{Math.round(controls.intensity * 100)}%</span>
          </div>
          <input
            id="intensity-slider"
            type="range"
            min={0}
            max={100}
            step={1}
            disabled={!controls.profileEnabled && !controls.targetEnabled}
            value={Math.round(controls.intensity * 100)}
            onChange={(e) => onChangeIntensity(Number(e.target.value) / 100)}
          />
        </div>

        <div className={`section-body ${!controls.targetEnabled ? "disabled-block" : ""}`}>
          <label className="checkbox-pill">
            <input
              type="checkbox"
              disabled={!controls.targetEnabled}
              checked={controls.stereoEnhance}
              onChange={(e) => onToggleStereoEnhance(e.target.checked)}
            />
            <span>Stereo-Image Enhancement (M/S width + 110 Hz Side HPF)</span>
          </label>

          <div className="target-section">
            <div className="control-label">
              <span>Platform Target</span>
              <span className="mono">
                {controls.targetEnabled
                  ? `${controls.targetLufs.toFixed(1)} LUFS · ${displayedDbtp.toFixed(1)} dBTP`
                  : "Bypassed (original level)"}
              </span>
            </div>
            <div className="target-pills">
              {targets.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  disabled={!controls.targetEnabled}
                  className={`btn ${controls.targetId === t.id ? "active" : ""}`}
                  onClick={() => onSelectTargetPreset(t)}
                >
                  {t.name} ({t.target_lufs} LUFS)
                </button>
              ))}
              <button
                type="button"
                disabled={!controls.targetEnabled}
                className={`btn ${controls.targetId === "custom" ? "active" : ""}`}
                onClick={() => onChangeCustomLufs(controls.targetLufs)}
              >
                Custom
              </button>
            </div>

            {controls.targetId === "custom" && (
              <div className="control-row">
                <div className="control-label">
                  <label htmlFor="custom-lufs-slider">Custom Loudness</label>
                  <span className="mono">{controls.targetLufs.toFixed(1)} LUFS</span>
                </div>
                <input
                  id="custom-lufs-slider"
                  type="range"
                  min={-20}
                  max={-8}
                  step={0.5}
                  disabled={!controls.targetEnabled}
                  value={controls.targetLufs}
                  onChange={(e) => onChangeCustomLufs(Number(e.target.value))}
                />
              </div>
            )}

            {autoGuardActive && (
              <div className="info-note">
                Hotter than −14.0 LUFS: true-peak ceiling automatically tightened to −2.0 dBTP to
                prevent streaming codec clipping.
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
};
