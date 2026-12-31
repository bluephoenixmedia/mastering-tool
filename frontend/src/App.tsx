import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  deleteJob,
  enqueueExport,
  type ExportFormatValue,
  fetchDecodedAudioBuffer,
  fetchJob,
  fetchProfilesAndTargets,
  listJobs,
  type MasteringJob,
  type PlatformTargetInfo,
  type ReferenceProfileInfo,
  updatePreview,
  uploadCustomReference,
  uploadMasteringJob,
} from "./api/client";
import { ABAudioPlayer, type ABMode } from "./audio/abPlayer";
import { ABPlayerBar } from "./components/ABPlayerBar";
import { ExportPanel } from "./components/ExportPanel";
import { JobHistoryPanel } from "./components/JobHistoryPanel";
import { MasteringControlsPanel } from "./components/MasteringControlsPanel";
import { MasteringVisualizer } from "./components/MasteringVisualizer";
import { PreviewStatusBar, type PreviewRenderStage } from "./components/PreviewStatusBar";
import { WaveformPreview } from "./components/WaveformPreview";
import {
  createDebouncedRunner,
  DEFAULT_STUDIO_CONTROLS,
  effectiveTruePeakCeiling,
  type StudioControlsState,
} from "./state/controls";

function inferTargetId(lufs: number, targets: PlatformTargetInfo[]): StudioControlsState["targetId"] {
  const match = targets.find((t) => Math.abs(t.target_lufs - lufs) < 0.05);
  return (match?.id as StudioControlsState["targetId"]) ?? "custom";
}

function formatSettingsLabel(controls: StudioControlsState, profiles: ReferenceProfileInfo[]): string {
  const profName =
    controls.profileId === "custom"
      ? "Custom Ref"
      : (profiles.find((p) => p.id === controls.profileId)?.name ?? controls.profileId);
  const parts: string[] = [];
  if (controls.profileEnabled) {
    parts.push(`${profName} · ${Math.round(controls.intensity * 100)}%`);
  } else {
    parts.push("Profile OFF");
  }
  if (controls.targetEnabled) {
    parts.push(`${controls.targetLufs.toFixed(1)} LUFS`);
    if (controls.stereoEnhance) parts.push("Stereo+");
  } else {
    parts.push("Target OFF");
  }
  return parts.join(" · ");
}

function mergeJobPreservingClientMeta(prev: MasteringJob | null, next: MasteringJob): MasteringJob {
  if (!prev || prev.id !== next.id) return next;
  return {
    ...next,
    waveform: next.waveform ?? prev.waveform,
    analysis: next.analysis ?? prev.analysis,
    preview: {
      ...next.preview,
      original_lufs: next.preview.original_lufs ?? prev.preview.original_lufs,
      mastered_lufs: next.preview.mastered_lufs ?? prev.preview.mastered_lufs,
    },
  };
}

export const App: React.FC = () => {
  const playerRef = useRef<ABAudioPlayer | null>(null);
  const activeJobIdRef = useRef<string | null>(null);
  const previewAbortRef = useRef<AbortController | null>(null);
  const previewSeqRef = useRef(0);
  const profilesRef = useRef<ReferenceProfileInfo[]>([]);
  const [profiles, setProfiles] = useState<ReferenceProfileInfo[]>([]);
  const [targets, setTargets] = useState<PlatformTargetInfo[]>([]);
  const [history, setHistory] = useState<MasteringJob[]>([]);

  const [job, setJob] = useState<MasteringJob | null>(null);
  const [controls, setControls] = useState<StudioControlsState>(DEFAULT_STUDIO_CONTROLS);
  const [hasCustomRef, setHasCustomRef] = useState(false);
  const [exportFormat, setExportFormat] = useState<ExportFormatValue>("wav24");

  const [busy, setBusy] = useState(false);
  const [renderingPreview, setRenderingPreview] = useState(false);
  const [previewStage, setPreviewStage] = useState<PreviewRenderStage>("idle");
  const [pendingLabel, setPendingLabel] = useState<string | null>(null);
  const [audibleLabel, setAudibleLabel] = useState<string>("Balanced · 70% · -14.0 LUFS");
  const [previewRevision, setPreviewRevision] = useState(0);
  const [exporting, setExporting] = useState(false);
  const [draggingFile, setDraggingFile] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const [mode, setMode] = useState<ABMode>("B");
  const [bypassAll, setBypassAll] = useState(false);
  const [loop, setLoop] = useState(true);
  const [playheadSec, setPlayheadSec] = useState(0);

  useEffect(() => {
    void Promise.all([fetchProfilesAndTargets(), listJobs()])
      .then(([meta, jobs]) => {
        profilesRef.current = meta.profiles;
        setProfiles(meta.profiles);
        setTargets(meta.targets);
        setHistory(jobs);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to initialize studio");
      });
  }, []);

  useEffect(() => {
    const id = window.setInterval(() => {
      const p = playerRef.current;
      if (p) {
        setIsPlaying(p.isPlaying);
        setPlayheadSec(p.getPositionSec());
      }
    }, 100);
    return () => {
      window.clearInterval(id);
      playerRef.current?.dispose();
      playerRef.current = null;
    };
  }, []);

  useEffect(() => {
    activeJobIdRef.current = job?.id ?? null;
  }, [job?.id]);

  // Poll active Mastering Job while queued or processing
  useEffect(() => {
    if (!job || (job.status !== "queued" && job.status !== "processing")) {
      return;
    }
    const timer = window.setInterval(() => {
      void fetchJob(job.id)
        .then((latest) => {
          if (activeJobIdRef.current === latest.id) {
            setJob((prev) => mergeJobPreservingClientMeta(prev, latest));
            if (latest.status === "completed" || latest.status === "failed") {
              setExporting(false);
            }
          }
          setHistory((prev) => prev.map((item) => (item.id === latest.id ? latest : item)));
        })
        .catch(() => {
          // keep polling transiently
        });
    }, 500);
    return () => window.clearInterval(timer);
  }, [job?.id, job?.status]);

  const ensurePlayer = (): ABAudioPlayer => {
    if (!playerRef.current) {
      playerRef.current = new ABAudioPlayer();
    }
    return playerRef.current;
  };

  const loadJobPreviews = async (nextJob: MasteringJob, signal?: AbortSignal) => {
    const player = ensurePlayer();
    const [origBuf, mastBuf] = await Promise.all([
      fetchDecodedAudioBuffer(nextJob.preview.original_url, player.context, signal),
      fetchDecodedAudioBuffer(nextJob.preview.mastered_url, player.context, signal),
    ]);
    if (signal?.aborted) return;
    player.setBuffers(
      origBuf,
      mastBuf,
      nextJob.preview.original_lufs,
      nextJob.preview.mastered_lufs
    );
  };

  const debouncedPreview = useMemo(
    () =>
      createDebouncedRunner<{ jobId: string; next: StudioControlsState; startSec?: number }>(
        ({ jobId, next, startSec }) => {
          previewAbortRef.current?.abort();
          const controller = new AbortController();
          previewAbortRef.current = controller;
          const seq = ++previewSeqRef.current;

          setRenderingPreview(true);
          setPreviewStage("rendering");
          setError(null);

          void updatePreview(
            jobId,
            {
              profile_id: next.profileId,
              intensity: next.intensity,
              stereo_enhance: next.stereoEnhance,
              profile_enabled: next.profileEnabled,
              target_enabled: next.targetEnabled,
              target_lufs: next.targetLufs,
              target_dbtp: next.targetDbtp,
              start_sec: startSec,
            },
            controller.signal
          )
            .then(async (updated) => {
              if (controller.signal.aborted || seq !== previewSeqRef.current || activeJobIdRef.current !== updated.id) {
                return;
              }
              setPreviewStage("loading");
              setJob((prev) => mergeJobPreservingClientMeta(prev, updated));
              await loadJobPreviews(updated, controller.signal);
              if (controller.signal.aborted || seq !== previewSeqRef.current) return;
              setAudibleLabel(formatSettingsLabel(next, profilesRef.current));
              setPendingLabel(null);
              setPreviewRevision((r) => r + 1);
              setPreviewStage("live");
            })
            .catch((err) => {
              if (controller.signal.aborted) return;
              setError(err instanceof Error ? err.message : "Preview update failed");
              setPreviewStage("idle");
            })
            .finally(() => {
              if (seq === previewSeqRef.current) {
                setRenderingPreview(false);
              }
            });
        },
        220
      ),
    []
  );

  useEffect(
    () => () => {
      debouncedPreview.cancel();
      previewAbortRef.current?.abort();
    },
    [debouncedPreview]
  );

  const applyControlsAndPreview = (
    updater: (prev: StudioControlsState) => StudioControlsState,
    startSec?: number
  ) => {
    setControls((prev) => {
      const next = updater(prev);
      if (job) {
        setPendingLabel(formatSettingsLabel(next, profilesRef.current));
        setPreviewStage("queued");
        debouncedPreview.schedule({ jobId: job.id, next, startSec });
      }
      return next;
    });
  };

  const handleUpload = async (file: File) => {
    debouncedPreview.cancel();
    previewAbortRef.current?.abort();
    setExporting(false);
    setError(null);
    setBusy(true);
    try {
      const created = await uploadMasteringJob(file);
      activeJobIdRef.current = created.id;
      setJob(created);
      setHasCustomRef(created.profile_id === "custom");
      const nextControls: StudioControlsState = {
        ...DEFAULT_STUDIO_CONTROLS,
        profileId: created.profile_id,
        profileEnabled: created.controls.profile_enabled ?? true,
        targetEnabled: created.controls.target_enabled ?? true,
        intensity: created.controls.intensity,
        stereoEnhance: created.controls.stereo_enhance,
        targetId: inferTargetId(created.controls.target_lufs, targets),
        targetLufs: created.controls.target_lufs,
        targetDbtp: created.controls.target_dbtp,
      };
      setControls(nextControls);
      setHistory((prev) => [created, ...prev.filter((j) => j.id !== created.id)]);
      await loadJobPreviews(created);
      setAudibleLabel(formatSettingsLabel(nextControls, profilesRef.current));
      setPendingLabel(null);
      setPreviewStage("live");
      setPreviewRevision((r) => r + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleUploadCustomReference = async (file: File) => {
    if (!job) return;
    debouncedPreview.cancel();
    previewAbortRef.current?.abort();
    setError(null);
    setRenderingPreview(true);
    setPendingLabel("Custom Ref");
    setPreviewStage("rendering");
    try {
      const updated = await uploadCustomReference(job.id, file);
      setHasCustomRef(true);
      const nextControls = { ...controls, profileId: "custom", profileEnabled: true };
      setControls(nextControls);
      setJob((prev) => mergeJobPreservingClientMeta(prev, updated));
      setPreviewStage("loading");
      await loadJobPreviews(updated);
      setAudibleLabel(formatSettingsLabel(nextControls, profilesRef.current));
      setPendingLabel(null);
      setPreviewRevision((r) => r + 1);
      setPreviewStage("live");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Custom reference upload failed");
      setPreviewStage("idle");
    } finally {
      setRenderingPreview(false);
    }
  };

  const handleSelectHistoryJob = async (selected: MasteringJob) => {
    debouncedPreview.cancel();
    previewAbortRef.current?.abort();
    setExporting(false);
    setError(null);
    setBusy(true);
    try {
      const latest = await fetchJob(selected.id);
      activeJobIdRef.current = latest.id;
      setJob(latest);
      setHasCustomRef(latest.profile_id === "custom");
      const nextControls: StudioControlsState = {
        ...DEFAULT_STUDIO_CONTROLS,
        profileId: latest.profile_id,
        profileEnabled: latest.controls.profile_enabled ?? true,
        targetEnabled: latest.controls.target_enabled ?? true,
        intensity: latest.controls.intensity,
        stereoEnhance: latest.controls.stereo_enhance,
        targetId: inferTargetId(latest.controls.target_lufs, targets),
        targetLufs: latest.controls.target_lufs,
        targetDbtp: latest.controls.target_dbtp,
      };
      setControls(nextControls);
      await loadJobPreviews(latest);
      setAudibleLabel(formatSettingsLabel(nextControls, profilesRef.current));
      setPendingLabel(null);
      setPreviewStage("live");
      setPreviewRevision((r) => r + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load saved job");
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteHistoryJob = async (jobId: string) => {
    if (job?.id === jobId) {
      debouncedPreview.cancel();
      setExporting(false);
    }
    setError(null);
    try {
      await deleteJob(jobId);
      setHistory((prev) => prev.filter((j) => j.id !== jobId));
      if (job?.id === jobId) {
        activeJobIdRef.current = null;
        playerRef.current?.pause();
        setJob(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete job");
    }
  };

  const handleStartExport = async () => {
    if (!job) return;
    setError(null);
    setExporting(true);
    try {
      const queued = await enqueueExport(job.id, exportFormat);
      setJob((prev) => mergeJobPreservingClientMeta(prev, queued));
      setHistory((prev) => prev.map((item) => (item.id === queued.id ? queued : item)));
    } catch (err) {
      setExporting(false);
      setError(err instanceof Error ? err.message : "Failed to start export");
    }
  };

  const handleTogglePlay = async () => {
    const player = ensurePlayer();
    if (player.isPlaying) {
      player.pause();
      setIsPlaying(false);
    } else {
      await player.play();
      setIsPlaying(true);
    }
  };

  return (
    <main className="studio-shell">
      <header className="studio-header">
        <h1>Stereo Mastering Studio</h1>
        <span className="badge">Local · Permissive DSP</span>
      </header>

      <section className="upload-panel">
        <label
          className={`dropzone ${draggingFile ? "dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            if (!busy) setDraggingFile(true);
          }}
          onDragLeave={() => setDraggingFile(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDraggingFile(false);
            if (busy) return;
            const dropped = e.dataTransfer.files?.[0];
            if (dropped) void handleUpload(dropped);
          }}
        >
          <input
            type="file"
            accept=".wav,.flac,.aiff,.aif,.ogg,.opus,.mp3,.m4a,.aac"
            disabled={busy}
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleUpload(f);
            }}
          />
          <span>
            {busy
              ? "Analyzing & rendering 30s Preview Segment…"
              : job
                ? `Loaded: ${job.filename} (${job.sample_rate} Hz) — drop or click to replace`
                : "Drop or select a stereo audio track (WAV, FLAC, AIFF, OGG, MP3)"}
          </span>
        </label>
        {error && <div className="error-banner">{error}</div>}
      </section>

      {job && (
        <>
          <section className="preview-section">
            <WaveformPreview
              peaks={job.waveform ?? []}
              durationSec={job.duration_sec}
              previewStartSec={job.preview.start_sec}
              previewDurationSec={job.preview.duration_sec}
              playheadSec={playheadSec}
              disabled={busy || renderingPreview}
              onReposition={(s) => applyControlsAndPreview((prev) => prev, s)}
            />
            <ABPlayerBar
              isPlaying={isPlaying}
              mode={mode}
              bypassAll={bypassAll}
              loudnessMatch={controls.loudnessMatch}
              loop={loop}
              busy={busy}
              originalLufs={job.preview.original_lufs}
              masteredLufs={job.preview.mastered_lufs}
              onTogglePlay={() => void handleTogglePlay()}
              onSetMode={(nextMode) => {
                setMode(nextMode);
                playerRef.current?.setMode(nextMode);
              }}
              onToggleBypassAll={() => {
                const next = !bypassAll;
                setBypassAll(next);
                playerRef.current?.setBypassAll(next);
              }}
              onToggleLoudnessMatch={() => {
                setControls((prev) => {
                  const next = !prev.loudnessMatch;
                  playerRef.current?.setLoudnessMatch(next);
                  return { ...prev, loudnessMatch: next };
                });
              }}
              onToggleLoop={() => {
                const next = !loop;
                setLoop(next);
                playerRef.current?.setLoop(next);
              }}
            />
            <PreviewStatusBar
              stage={previewStage}
              pendingLabel={pendingLabel}
              audibleLabel={bypassAll ? "Exact Untouched Original (Bypass)" : audibleLabel}
              revision={previewRevision}
            />
          </section>

          <MasteringVisualizer
            analysis={job.analysis}
            profileName={
              controls.profileId === "custom"
                ? "Custom Reference"
                : (profiles.find((p) => p.id === controls.profileId)?.name ?? controls.profileId)
            }
            profileEnabled={controls.profileEnabled}
            targetEnabled={controls.targetEnabled}
            bypassAll={bypassAll}
          />

          <MasteringControlsPanel
            profiles={profiles}
            targets={targets}
            controls={controls}
            hasCustomReference={hasCustomRef}
            renderingPreview={renderingPreview}
            onToggleProfileEnabled={(profileEnabled) =>
              applyControlsAndPreview((prev) => ({ ...prev, profileEnabled }))
            }
            onToggleTargetEnabled={(targetEnabled) =>
              applyControlsAndPreview((prev) => ({ ...prev, targetEnabled }))
            }
            onSelectProfile={(profileId) =>
              applyControlsAndPreview((prev) => ({ ...prev, profileId }))
            }
            onUploadCustomReference={(f) => void handleUploadCustomReference(f)}
            onChangeIntensity={(intensity) =>
              applyControlsAndPreview((prev) => ({ ...prev, intensity }))
            }
            onToggleStereoEnhance={(stereoEnhance) =>
              applyControlsAndPreview((prev) => ({ ...prev, stereoEnhance }))
            }
            onSelectTargetPreset={(t) =>
              applyControlsAndPreview((prev) => ({
                ...prev,
                targetId: t.id as StudioControlsState["targetId"],
                targetLufs: t.target_lufs,
                targetDbtp: t.target_dbtp,
              }))
            }
            onChangeCustomLufs={(lufs) =>
              applyControlsAndPreview((prev) => ({
                ...prev,
                targetId: "custom",
                targetLufs: lufs,
                targetDbtp: effectiveTruePeakCeiling(lufs),
              }))
            }
          />

          <ExportPanel
            job={job}
            exportFormat={exportFormat}
            exporting={exporting}
            onChangeFormat={setExportFormat}
            onStartExport={() => void handleStartExport()}
          />
        </>
      )}

      <JobHistoryPanel
        jobs={history}
        activeJobId={job?.id ?? null}
        onSelectJob={(j) => void handleSelectHistoryJob(j)}
        onDeleteJob={(id) => void handleDeleteHistoryJob(id)}
      />
    </main>
  );
};
