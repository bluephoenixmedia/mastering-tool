import React from "react";

export type PreviewRenderStage = "idle" | "queued" | "rendering" | "loading" | "live";

interface PreviewStatusBarProps {
  stage: PreviewRenderStage;
  pendingLabel: string | null;
  audibleLabel: string;
  revision: number;
}

const STAGE_PROGRESS: Record<PreviewRenderStage, number> = {
  idle: 100,
  queued: 22,
  rendering: 64,
  loading: 88,
  live: 100,
};

const STAGE_TEXT: Record<PreviewRenderStage, string> = {
  idle: "Live in Preview",
  queued: "Queued change…",
  rendering: "Analyzing & rendering 30s preview on CPU…",
  loading: "Swapping live audio buffer…",
  live: "Live in Preview (Updated)",
};

export const PreviewStatusBar: React.FC<PreviewStatusBarProps> = ({
  stage,
  pendingLabel,
  audibleLabel,
  revision,
}) => {
  const pct = STAGE_PROGRESS[stage];
  const isBusy = stage === "queued" || stage === "rendering" || stage === "loading";

  return (
    <div
      key={stage === "live" ? `live-${revision}` : "busy"}
      className={`preview-status-bar stage-${stage}`}
      role="status"
      aria-live="polite"
    >
      <div className="preview-status-row">
        <div className="preview-status-left">
          <span className={`status-dot ${isBusy ? "pulsing" : "ready"}`} />
          <strong>{STAGE_TEXT[stage]}</strong>
          {isBusy && pendingLabel && (
            <span className="status-target">→ {pendingLabel}</span>
          )}
        </div>
        <div className="preview-status-right mono">
          Now audible: <strong>{audibleLabel}</strong>
        </div>
      </div>
      <div className="progress-track">
        <div
          className={`progress-fill ${isBusy ? "animated" : ""}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
};
