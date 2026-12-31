import React, { useEffect, useRef, useState } from "react";
import {
  fetchDecodedAudioBuffer,
  type MasteringJob,
  updatePreview,
  uploadMasteringJob,
} from "./api/client";
import { ABAudioPlayer, type ABMode } from "./audio/abPlayer";
import { ABPlayerBar } from "./components/ABPlayerBar";
import { WaveformPreview } from "./components/WaveformPreview";

export const App: React.FC = () => {
  const playerRef = useRef<ABAudioPlayer | null>(null);
  const [job, setJob] = useState<MasteringJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [draggingFile, setDraggingFile] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [isPlaying, setIsPlaying] = useState(false);
  const [mode, setMode] = useState<ABMode>("B");
  const [loudnessMatch, setLoudnessMatch] = useState(true);
  const [loop, setLoop] = useState(true);
  const [playheadSec, setPlayheadSec] = useState(0);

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

  const ensurePlayer = (): ABAudioPlayer => {
    if (!playerRef.current) {
      playerRef.current = new ABAudioPlayer();
    }
    return playerRef.current;
  };

  const loadJobPreviews = async (nextJob: MasteringJob) => {
    const player = ensurePlayer();
    const [origBuf, mastBuf] = await Promise.all([
      fetchDecodedAudioBuffer(nextJob.preview.original_url, player.context),
      fetchDecodedAudioBuffer(nextJob.preview.mastered_url, player.context),
    ]);
    player.setBuffers(
      origBuf,
      mastBuf,
      nextJob.preview.original_lufs,
      nextJob.preview.mastered_lufs
    );
  };

  const handleUpload = async (file: File) => {
    setError(null);
    setBusy(true);
    try {
      const created = await uploadMasteringJob(file);
      setJob(created);
      await loadJobPreviews(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  };

  const handleReposition = async (newStartSec: number) => {
    if (!job) return;
    setError(null);
    setBusy(true);
    try {
      const updated = await updatePreview(job.id, {
        profile_id: job.profile_id,
        intensity: job.controls.intensity,
        stereo_enhance: job.controls.stereo_enhance,
        target_lufs: job.controls.target_lufs,
        target_dbtp: job.controls.target_dbtp,
        start_sec: newStartSec,
      });
      setJob({ ...updated, waveform: job.waveform });
      await loadJobPreviews(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Preview update failed");
    } finally {
      setBusy(false);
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

  const handleSetMode = (nextMode: ABMode) => {
    setMode(nextMode);
    playerRef.current?.setMode(nextMode);
  };

  const handleToggleLoudnessMatch = () => {
    const next = !loudnessMatch;
    setLoudnessMatch(next);
    playerRef.current?.setLoudnessMatch(next);
  };

  const handleToggleLoop = () => {
    const next = !loop;
    setLoop(next);
    playerRef.current?.setLoop(next);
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
        <section className="preview-section">
          <WaveformPreview
            peaks={job.waveform ?? []}
            durationSec={job.duration_sec}
            previewStartSec={job.preview.start_sec}
            previewDurationSec={job.preview.duration_sec}
            playheadSec={playheadSec}
            disabled={busy}
            onReposition={(s) => void handleReposition(s)}
          />
          <ABPlayerBar
            isPlaying={isPlaying}
            mode={mode}
            loudnessMatch={loudnessMatch}
            loop={loop}
            busy={busy}
            originalLufs={job.preview.original_lufs}
            masteredLufs={job.preview.mastered_lufs}
            onTogglePlay={() => void handleTogglePlay()}
            onSetMode={handleSetMode}
            onToggleLoudnessMatch={handleToggleLoudnessMatch}
            onToggleLoop={handleToggleLoop}
          />
        </section>
      )}
    </main>
  );
};
