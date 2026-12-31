import React from "react";
import type { ABMode } from "../audio/abPlayer";

interface ABPlayerBarProps {
  isPlaying: boolean;
  mode: ABMode;
  loudnessMatch: boolean;
  loop: boolean;
  busy: boolean;
  originalLufs: number | null;
  masteredLufs: number | null;
  onTogglePlay: () => void;
  onSetMode: (mode: ABMode) => void;
  onToggleLoudnessMatch: () => void;
  onToggleLoop: () => void;
}

export const ABPlayerBar: React.FC<ABPlayerBarProps> = ({
  isPlaying,
  mode,
  loudnessMatch,
  loop,
  busy,
  originalLufs,
  masteredLufs,
  onTogglePlay,
  onSetMode,
  onToggleLoudnessMatch,
  onToggleLoop,
}) => {
  return (
    <div className="ab-bar">
      <button
        type="button"
        className="btn primary"
        onClick={onTogglePlay}
        disabled={busy}
      >
        {isPlaying ? "Pause" : "Play Preview"}
      </button>

      <div className="ab-toggle" role="group" aria-label="A/B Comparison">
        <button
          type="button"
          className={`btn ${mode === "A" ? "active" : ""}`}
          onClick={() => onSetMode("A")}
        >
          A · Original{originalLufs !== null ? ` (${originalLufs.toFixed(1)} LUFS)` : ""}
        </button>
        <button
          type="button"
          className={`btn ${mode === "B" ? "active" : ""}`}
          onClick={() => onSetMode("B")}
        >
          B · Mastered{masteredLufs !== null ? ` (${masteredLufs.toFixed(1)} LUFS)` : ""}
        </button>
      </div>

      <label className="checkbox-pill">
        <input
          type="checkbox"
          checked={loudnessMatch}
          onChange={onToggleLoudnessMatch}
        />
        <span>A/B Loudness Match</span>
      </label>

      <label className="checkbox-pill">
        <input type="checkbox" checked={loop} onChange={onToggleLoop} />
        <span>Loop</span>
      </label>
    </div>
  );
};
