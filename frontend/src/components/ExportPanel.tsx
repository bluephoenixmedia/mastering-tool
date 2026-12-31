import React from "react";
import type { ExportFormatValue, MasteringJob } from "../api/client";
import { canDownloadExport } from "../state/controls";

interface ExportPanelProps {
  job: MasteringJob;
  exportFormat: ExportFormatValue;
  exporting: boolean;
  onChangeFormat: (fmt: ExportFormatValue) => void;
  onStartExport: () => void;
}

const FORMAT_OPTIONS: Array<{ value: ExportFormatValue; label: string }> = [
  { value: "wav24", label: "24-bit WAV (Lossless Default)" },
  { value: "wav16", label: "16-bit WAV (CD Rate)" },
  { value: "flac24", label: "24-bit FLAC (Lossless Compressed)" },
  { value: "opus", label: "OGG / OPUS (Patent-Free Lossy)" },
];

export const ExportPanel: React.FC<ExportPanelProps> = ({
  job,
  exportFormat,
  exporting,
  onChangeFormat,
  onStartExport,
}) => {
  const downloadable = canDownloadExport(job);
  const qa = job.qa_report;
  const inProgress = exporting || job.status === "queued" || job.status === "processing";

  return (
    <section className="card">
      <div className="card-header">
        <h2>Full-Track Export & QA Gate</h2>
        <span className={`status-badge status-${job.status}`}>{job.status}</span>
      </div>

      <div className="export-row">
        <select
          aria-label="Export format"
          className="select-input"
          value={exportFormat}
          disabled={inProgress}
          onChange={(e) => onChangeFormat(e.target.value as ExportFormatValue)}
        >
          {FORMAT_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>

        <button
          type="button"
          className="btn primary"
          disabled={inProgress}
          onClick={onStartExport}
        >
          {inProgress ? "Rendering & Verifying QA Gate…" : "Export Full Master"}
        </button>

        {downloadable && job.export_url && (
          <a className="btn active" href={job.export_url} download>
            Download Verified Master
          </a>
        )}
      </div>

      {qa && (
        <div className={`qa-box ${qa.passed ? "qa-pass" : "qa-fail"}`}>
          <div className="qa-title">
            <strong>QA Gate: {qa.passed ? "PASS" : "FAILED"}</strong>
            <span className="mono">
              {qa.measured_lufs !== null ? `${qa.measured_lufs.toFixed(2)} LUFS` : "Silent"} ·{" "}
              {qa.measured_dbtp !== null ? `${qa.measured_dbtp.toFixed(2)} dBTP` : "—"} ·{" "}
              {qa.sample_rate} Hz · {qa.samples.toLocaleString()} samples
            </span>
          </div>
          {qa.warnings.length > 0 && (
            <ul className="qa-list">
              {qa.warnings.map((w, i) => (
                <li key={i}>Warning: {w}</li>
              ))}
            </ul>
          )}
          {qa.failures.length > 0 && (
            <ul className="qa-list">
              {qa.failures.map((f, i) => (
                <li key={i}>{f}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {job.status === "failed" && job.error_message && !qa && (
        <div className="error-banner">{job.error_message}</div>
      )}
    </section>
  );
};
