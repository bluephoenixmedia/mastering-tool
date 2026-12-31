import { describe, expect, it, vi } from "vitest";
import type { MasteringJob } from "../api/client";
import {
  DEFAULT_STUDIO_CONTROLS,
  canDownloadExport,
  createDebouncedRunner,
  effectiveTruePeakCeiling,
} from "./controls";

describe("DEFAULT_STUDIO_CONTROLS", () => {
  it("matches settled MVP defaults (Balanced, 70%, Stereo OFF, Loudness Match ON, -14 LUFS)", () => {
    expect(DEFAULT_STUDIO_CONTROLS.profileId).toBe("balanced");
    expect(DEFAULT_STUDIO_CONTROLS.intensity).toBe(0.7);
    expect(DEFAULT_STUDIO_CONTROLS.stereoEnhance).toBe(false);
    expect(DEFAULT_STUDIO_CONTROLS.loudnessMatch).toBe(true);
    expect(DEFAULT_STUDIO_CONTROLS.targetId).toBe("spotify");
    expect(DEFAULT_STUDIO_CONTROLS.targetLufs).toBe(-14.0);
    expect(DEFAULT_STUDIO_CONTROLS.targetDbtp).toBe(-1.0);
  });
});

describe("effectiveTruePeakCeiling", () => {
  it("auto-tightens to -2.0 dBTP whenever target LUFS is hotter than -14.0", () => {
    expect(effectiveTruePeakCeiling(-16.0)).toBe(-1.0);
    expect(effectiveTruePeakCeiling(-14.0)).toBe(-1.0);
    expect(effectiveTruePeakCeiling(-13.5)).toBe(-2.0);
    expect(effectiveTruePeakCeiling(-11.0)).toBe(-2.0);
    expect(effectiveTruePeakCeiling(-8.0)).toBe(-2.0);
  });
});

describe("createDebouncedRunner", () => {
  it("coalesces rapid calls into a single invocation after the delay", () => {
    vi.useFakeTimers();
    const fn = vi.fn();
    const debounced = createDebouncedRunner(fn, 250);

    debounced.schedule("first");
    vi.advanceTimersByTime(100);
    debounced.schedule("second");
    vi.advanceTimersByTime(100);
    debounced.schedule("third");
    expect(fn).not.toHaveBeenCalled();

    vi.advanceTimersByTime(250);
    expect(fn).toHaveBeenCalledTimes(1);
    expect(fn).toHaveBeenCalledWith("third");

    debounced.schedule("cancelled");
    debounced.cancel();
    vi.advanceTimersByTime(300);
    expect(fn).toHaveBeenCalledTimes(1);
    vi.useRealTimers();
  });
});

describe("canDownloadExport", () => {
  const baseJob: MasteringJob = {
    id: "j1",
    status: "completed",
    filename: "song.wav",
    sample_rate: 48000,
    duration_sec: 120,
    preview_start_sec: 30,
    profile_id: "balanced",
    controls: { intensity: 0.7, stereo_enhance: false, target_lufs: -14, target_dbtp: -1 },
    qa_report: {
      passed: true,
      file_bytes: 1000,
      sample_rate: 48000,
      channels: 2,
      samples: 48000,
      measured_lufs: -14.0,
      measured_dbtp: -1.02,
      has_nan_inf: false,
      warnings: [],
      failures: [],
      attempts: 1,
    },
    export_format: "wav24",
    error_message: null,
    created_at: "2026-12-31T00:00:00Z",
    updated_at: "2026-12-31T00:00:00Z",
    preview: {
      start_sec: 30,
      duration_sec: 30,
      original_url: "/api/jobs/j1/audio/preview_original",
      mastered_url: "/api/jobs/j1/audio/preview_mastered",
      original_lufs: -20,
      mastered_lufs: -14,
    },
    export_url: "/api/jobs/j1/audio/export",
  };

  it("allows download only when completed and QA Gate passed", () => {
    expect(canDownloadExport(baseJob)).toBe(true);
    expect(canDownloadExport({ ...baseJob, status: "processing" })).toBe(false);
    expect(
      canDownloadExport({ ...baseJob, qa_report: { ...baseJob.qa_report!, passed: false } })
    ).toBe(false);
    expect(canDownloadExport({ ...baseJob, export_url: null })).toBe(false);
  });
});
