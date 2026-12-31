import type { MasteringJob } from "../api/client";

export interface StudioControlsState {
  profileId: string;
  profileEnabled: boolean;
  targetEnabled: boolean;
  intensity: number;
  stereoEnhance: boolean;
  loudnessMatch: boolean;
  targetId: "spotify" | "apple_music" | "club" | "custom";
  targetLufs: number;
  targetDbtp: number;
}

export const DEFAULT_STUDIO_CONTROLS: StudioControlsState = {
  profileId: "balanced",
  profileEnabled: true,
  targetEnabled: true,
  intensity: 0.7,
  stereoEnhance: false,
  loudnessMatch: true,
  targetId: "spotify",
  targetLufs: -14.0,
  targetDbtp: -1.0,
};

export function effectiveTruePeakCeiling(targetLufs: number): number {
  return targetLufs > -14.0 ? -2.0 : -1.0;
}

export function canDownloadExport(job: MasteringJob | null): boolean {
  return Boolean(
    job &&
      job.status === "completed" &&
      job.qa_report?.passed === true &&
      job.export_url
  );
}

export interface DebouncedRunner<T> {
  schedule: (arg: T) => void;
  cancel: () => void;
}

export function createDebouncedRunner<T>(
  fn: (arg: T) => void,
  delayMs = 250
): DebouncedRunner<T> {
  let timer: ReturnType<typeof setTimeout> | null = null;
  return {
    schedule(arg: T) {
      if (timer !== null) {
        clearTimeout(timer);
      }
      timer = setTimeout(() => {
        timer = null;
        fn(arg);
      }, delayMs);
    },
    cancel() {
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
    },
  };
}
