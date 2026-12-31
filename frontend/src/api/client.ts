export interface ReferenceProfileInfo {
  id: string;
  name: string;
  description: string;
  target_crest_db: number;
  target_side_ratio_db: number;
}

export interface PlatformTargetInfo {
  id: string;
  name: string;
  target_lufs: number;
  target_dbtp: number;
}

export interface PreviewInfo {
  start_sec: number;
  duration_sec: number;
  original_url: string;
  mastered_url: string;
  original_lufs: number | null;
  mastered_lufs: number | null;
}

export interface JobControls {
  intensity: number;
  stereo_enhance: boolean;
  profile_enabled?: boolean;
  target_enabled?: boolean;
  target_lufs: number;
  target_dbtp: number;
}

export interface QAReportInfo {
  passed: boolean;
  file_bytes: number;
  sample_rate: number;
  channels: number;
  samples: number;
  measured_lufs: number | null;
  measured_dbtp: number | null;
  has_nan_inf: boolean;
  warnings: string[];
  failures: string[];
  attempts: number;
}

export interface EQBandApplied {
  freq_hz: number;
  kind: string;
  applied_gain_db: number;
}

export interface AnalysisMetrics {
  input_lufs: number | null;
  output_lufs: number | null;
  lufs_delta: number | null;
  input_crest_db: number;
  comp_ratio: number;
  warmth_drive: number;
  input_correlation: number;
  side_gain_delta_db: number;
}

export interface AnalysisPayload {
  freqs_hz: number[];
  input_spectrum_db: number[];
  reference_spectrum_db: number[];
  eq_curve_db: number[];
  eq_bands: EQBandApplied[];
  metrics: AnalysisMetrics;
}

export interface MasteringJob {
  id: string;
  status: "ready" | "queued" | "processing" | "completed" | "failed";
  filename: string;
  sample_rate: number;
  duration_sec: number;
  preview_start_sec: number;
  profile_id: string;
  controls: JobControls;
  qa_report: QAReportInfo | null;
  export_format: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  preview: PreviewInfo;
  export_url: string | null;
  waveform?: number[];
  analysis?: AnalysisPayload;
}

export interface PreviewUpdatePayload {
  profile_id: string;
  intensity: number;
  stereo_enhance: boolean;
  profile_enabled?: boolean;
  target_enabled?: boolean;
  target_lufs: number;
  target_dbtp?: number | null;
  start_sec?: number | null;
}

export type ExportFormatValue = "wav24" | "wav16" | "flac24" | "opus";

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = (await res.json()) as { detail?: string };
      if (err.detail) detail = err.detail;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export async function fetchProfilesAndTargets(): Promise<{
  profiles: ReferenceProfileInfo[];
  targets: PlatformTargetInfo[];
}> {
  return handleJson(await fetch("/api/profiles"));
}

export async function uploadMasteringJob(file: File, reference?: File | null): Promise<MasteringJob> {
  const form = new FormData();
  form.append("file", file);
  if (reference) {
    form.append("reference", reference);
  }
  return handleJson(await fetch("/api/jobs", { method: "POST", body: form }));
}

export async function updatePreview(
  jobId: string,
  payload: PreviewUpdatePayload,
  signal?: AbortSignal
): Promise<MasteringJob> {
  return handleJson(
    await fetch(`/api/jobs/${jobId}/preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    })
  );
}

export async function uploadCustomReference(
  jobId: string,
  reference: File
): Promise<MasteringJob> {
  const form = new FormData();
  form.append("reference", reference);
  return handleJson(
    await fetch(`/api/jobs/${jobId}/reference`, { method: "POST", body: form })
  );
}

export async function enqueueExport(
  jobId: string,
  exportFormat: ExportFormatValue
): Promise<MasteringJob> {
  return handleJson(
    await fetch(`/api/jobs/${jobId}/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ export_format: exportFormat }),
    })
  );
}

export async function fetchJob(jobId: string): Promise<MasteringJob> {
  return handleJson(await fetch(`/api/jobs/${jobId}`));
}

export async function listJobs(): Promise<MasteringJob[]> {
  const data = await handleJson<{ jobs: MasteringJob[] }>(await fetch("/api/jobs"));
  return data.jobs;
}

export async function deleteJob(jobId: string): Promise<void> {
  await handleJson(await fetch(`/api/jobs/${jobId}`, { method: "DELETE" }));
}

export async function fetchDecodedAudioBuffer(
  url: string,
  ctx: AudioContext,
  signal?: AbortSignal
): Promise<AudioBuffer> {
  const bust = `${url}${url.includes("?") ? "&" : "?"}t=${Date.now()}`;
  const res = await fetch(bust, { signal });
  if (!res.ok) {
    throw new Error(`Failed to fetch audio buffer (${res.status})`);
  }
  const arrayBuf = await res.arrayBuffer();
  return await ctx.decodeAudioData(arrayBuf);
}

export function clampPreviewStartSec(
  clickFraction: number,
  trackDurationSec: number,
  windowDurationSec = 30.0
): number {
  if (trackDurationSec <= windowDurationSec) return 0;
  const maxStart = trackDurationSec - windowDurationSec;
  const targetCenter = clickFraction * trackDurationSec;
  const rawStart = targetCenter - windowDurationSec / 2;
  return Math.round(Math.min(maxStart, Math.max(0, rawStart)) * 10) / 10;
}
