import React, { useRef, useState } from "react";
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
  const trackRef = useRef<HTMLDivElement | null>(null);
  const [dragStartSec, setDragStartSec] = useState<number | null>(null);

  const bars = peaks.length > 0 ? peaks : Array.from({ length: 120 }, () => 0.25);
  const safeDur = Math.max(durationSec, 0.1);
  const activeStartSec = dragStartSec ?? previewStartSec;
  const winLeftPct = (activeStartSec / safeDur) * 100;
  const winWidthPct = Math.min(100 - winLeftPct, (previewDurationSec / safeDur) * 100);
  const playheadPct = ((previewStartSec + playheadSec) / safeDur) * 100;

  const computeStartFromClientX = (clientX: number): number => {
    const el = trackRef.current;
    if (!el) return previewStartSec;
    const rect = el.getBoundingClientRect();
    const frac = Math.min(1, Math.max(0, (clientX - rect.left) / Math.max(rect.width, 1)));
    return clampPreviewStartSec(frac, durationSec, previewDurationSec);
  };

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (disabled || durationSec <= previewDurationSec) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    setDragStartSec(computeStartFromClientX(e.clientX));
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (dragStartSec === null) return;
    setDragStartSec(computeStartFromClientX(e.clientX));
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (dragStartSec === null) return;
    const finalStart = computeStartFromClientX(e.clientX);
    setDragStartSec(null);
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId);
    }
    onReposition(finalStart);
  };

  return (
    <div className="waveform-card">
      <div className="waveform-header">
        <span>30s Preview Segment</span>
        <span className="mono">
          {formatTime(activeStartSec)} – {formatTime(activeStartSec + previewDurationSec)} /{" "}
          {formatTime(durationSec)}
        </span>
      </div>
      <div
        ref={trackRef}
        className={`waveform-track ${disabled ? "disabled" : ""}`}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={() => setDragStartSec(null)}
        role="slider"
        aria-label="Preview Segment window"
        aria-valuemin={0}
        aria-valuemax={Math.max(0, durationSec - previewDurationSec)}
        aria-valuenow={activeStartSec}
        title="Click or drag on the waveform to reposition the 30s Preview Segment"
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
