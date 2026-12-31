import React from "react";
import type { ABMode } from "../audio/abPlayer";

interface ABPlayerBarProps {
  isPlaying: boolean;
  mode: ABMode;
  bypassAll: boolean;
  loudnessMatch: boolean;
  loop: boolean;
  busy: boolean;
  originalLufs: number | null;
  masteredLufs: number | null;
  onTogglePlay: () => void;
  onSetMode: (mode: ABMode) => void;
  onToggleBypassAll: () => void;
  onToggleLoudnessMatch: () => void;
  onToggleLoop: () => void;
}

export const ABPlayerBar: React.FC<ABPlayerBarProps> = ({
  isPlaying,
  mode,
  bypassAll,
  loudnessMatch,
  loop,
  busy,
  originalLufs,
  masteredLufs,
  onTogglePlay,
  onSetMode,
  onToggleBypassAll,
  onToggleLoudnessMatch,
  onToggleLoop,
}) => {
  return (
    <div className="ab-bar-wrap">
      <div className="ab-bar">
        <button
          type="button"
          className="btn primary"
          onClick={onTogglePlay}
          disabled={busy}
        >
          {isPlaying ? "Pause" : "Play Preview"}
        </button>

        <button
          type="button"
          className={`btn ${bypassAll ? "bypass-active" : ""}`}
          onClick={onToggleBypassAll}
          aria-pressed={bypassAll}
          title="Play the exact untouched original track at unity gain with zero processing and zero loudness matching"
        >
          {bypassAll ? "Bypass All: ON (Exact Original)" : "Bypass All (Exact Original)"}
        </button>

        <div className="ab-toggle" role="group" aria-label="A/B Comparison">
          <button
            type="button"
            className={`btn ${!bypassAll && mode === "A" ? "active" : ""}`}
            disabled={bypassAll}
            onClick={() => onSetMode("A")}
          >
            A · Original{originalLufs !== null ? ` (${originalLufs.toFixed(1)} LUFS)` : ""}
          </button>
          <button
            type="button"
            className={`btn ${!bypassAll && mode === "B" ? "active" : ""}`}
            disabled={bypassAll}
            onClick={() => onSetMode("B")}
          >
            B · Mastered{masteredLufs !== null ? ` (${masteredLufs.toFixed(1)} LUFS)` : ""}
          </button>
        </div>

        <label className={`checkbox-pill ${bypassAll ? "muted" : ""}`}>
          <input
            type="checkbox"
            checked={loudnessMatch}
            disabled={bypassAll}
            onChange={onToggleLoudnessMatch}
          />
          <span>A/B Loudness Match</span>
        </label>

        <label className="checkbox-pill">
          <input type="checkbox" checked={loop} onChange={onToggleLoop} />
          <span>Loop</span>
        </label>
      </div>

      {bypassAll && (
        <div className="bypass-banner">
          OVERALL BYPASS ACTIVE — Playing the exact untouched original track (0.0 dB unity gain, no
          Reference Profile, no Processing, no Platform Target, no loudness matching).
        </div>
      )}
    </div>
  );
};
