import React from "react";
import type { MasteringJob } from "../api/client";

interface JobHistoryPanelProps {
  jobs: MasteringJob[];
  activeJobId: string | null;
  onSelectJob: (job: MasteringJob) => void;
  onDeleteJob: (jobId: string) => void;
}

export const JobHistoryPanel: React.FC<JobHistoryPanelProps> = ({
  jobs,
  activeJobId,
  onSelectJob,
  onDeleteJob,
}) => {
  if (jobs.length === 0) return null;

  return (
    <section className="card">
      <h2>Local Mastering Jobs ({jobs.length})</h2>
      <ul className="history-list">
        {jobs.map((j) => (
          <li
            key={j.id}
            className={`history-item ${j.id === activeJobId ? "selected" : ""}`}
          >
            <div className="history-meta" onClick={() => onSelectJob(j)}>
              <strong>{j.filename}</strong>
              <span className="mono">
                {j.profile_id} · {j.controls.target_lufs.toFixed(1)} LUFS · {j.status}
              </span>
            </div>
            <div className="history-actions">
              <button type="button" className="btn" onClick={() => onSelectJob(j)}>
                Open
              </button>
              <button
                type="button"
                className="btn danger"
                onClick={() => onDeleteJob(j.id)}
              >
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
};
