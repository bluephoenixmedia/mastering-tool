import React from "react";
import { clampPreviewStartSec } from "../api/client";

interface WaveformPreviewProps {
  peaks: number[];
  durationSec: number;
  previewStartSec: number;
  previewDurationSec: number;
  playheadSec: number;
  disabled?: boolean;
  onReposition: (newStartSec: number) => void;
}

function formatTime(sec: number): string {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export const WaveformPreview: React.FC<WaveformPreviewProps> = ({
  peaks,
  durationSec,
  previewStartSec,
  previewDurationSec,
  playheadSec,
  disabled,
  onReposition,
}) => {
  const bars = peaks.length > 0 ? peaks : Array.from({ length: 120 }, () => 0.25);
  const safeDur = Math.max(durationSec, 0.1);
  const winLeftPct = (previewStartSec / safeDur) * 100;
  const winWidthPct = Math.min(100 - winLeftPct, (previewDurationSec / safeDur) * 100);
  const playheadPct = ((previewStartSec + playheadSec) / safeDur) * 100;

  const handleClick = (e: React.MouseEvent<HTMLDivElement>) => {
    if (disabled || durationSec <= previewDurationSec) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const frac = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
    const nextStart = clampPreviewStartSec(frac, durationSec, previewDurationSec);
    onReposition(nextStart);
  };

  return (
    <div className="waveform-card">
      <div className="waveform-header">
        <span>30s Preview Segment</span>
        <span className="mono">
          {formatTime(previewStartSec)} – {formatTime(previewStartSec + previewDurationSec)} /{" "}
          {formatTime(durationSec)}
        </span>
      </div>
      <div
        className={`waveform-track ${disabled ? "disabled" : ""}`}
        onClick={handleClick}
        role="slider"
        aria-label="Preview Segment window"
        aria-valuemin={0}
        aria-valuemax={Math.max(0, durationSec - previewDurationSec)}
        aria-valuenow={previewStartSec}
        title="Click anywhere on the waveform to reposition the 30s Preview Segment"
      >
        <div className="waveform-bars">
          {bars.map((amp, i) => (
            <div
              key={i}
              className="waveform-bar"
              style={{ height: `${Math.max(6, Math.min(100, amp * 100))}%` }}
            />
          ))}
        </div>
        <div
          className="preview-window"
          style={{ left: `${winLeftPct}%`, width: `${winWidthPct}%` }}
        />
        <div className="playhead" style={{ left: `${Math.min(100, playheadPct)}%` }} />
      </div>
    </div>
  );
};
