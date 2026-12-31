/**
 * Web Audio API sample-aligned dual-buffer A/B player (ADR-0002).
 * Starts Original (A) and Mastered (B) Preview Segment buffers on the exact same
 * AudioContext.currentTime and toggles via dual GainNodes with a 15 ms crossfade.
 */

export type ABMode = "A" | "B";

const CROSSFADE_SEC = 0.015;

export function computeLoudnessMatchGain(
  originalLufs: number | null,
  masteredLufs: number | null
): number {
  if (
    originalLufs === null ||
    masteredLufs === null ||
    !Number.isFinite(originalLufs) ||
    !Number.isFinite(masteredLufs)
  ) {
    return 1.0;
  }
  const deltaDb = masteredLufs - originalLufs;
  const linear = 10 ** (deltaDb / 20);
  return Math.min(10.0, Math.max(0.1, linear));
}

export class ABAudioPlayer {
  private readonly ctx: AudioContext;
  private originalBuffer: AudioBuffer | null = null;
  private masteredBuffer: AudioBuffer | null = null;
  private originalSource: AudioBufferSourceNode | null = null;
  private masteredSource: AudioBufferSourceNode | null = null;
  private originalGain: GainNode | null = null;
  private masteredGain: GainNode | null = null;

  private mode: ABMode = "B";
  private bypassAll = false;
  private loudnessMatch = true;
  private loop = true;
  private originalLufs: number | null = null;
  private masteredLufs: number | null = null;

  private playing = false;
  private startedAtCtxTime = 0;
  private pausedOffsetSec = 0;

  constructor(ctx?: AudioContext) {
    this.ctx = ctx ?? new AudioContext();
  }

  get context(): AudioContext {
    return this.ctx;
  }

  get isPlaying(): boolean {
    return this.playing;
  }

  get currentMode(): ABMode {
    return this.mode;
  }

  get durationSec(): number {
    return this.masteredBuffer?.duration ?? this.originalBuffer?.duration ?? 0;
  }

  getPositionSec(): number {
    const dur = this.durationSec;
    if (dur <= 0) return 0;
    if (!this.playing) return Math.min(this.pausedOffsetSec, dur);
    const elapsed = Math.max(0, this.ctx.currentTime - this.startedAtCtxTime) + this.pausedOffsetSec;
    return this.loop ? elapsed % dur : Math.min(elapsed, dur);
  }

  setBuffers(
    original: AudioBuffer,
    mastered: AudioBuffer,
    originalLufs: number | null,
    masteredLufs: number | null
  ): void {
    const wasPlaying = this.playing;
    const offset = this.getPositionSec();
    this.stopSources();
    this.originalBuffer = original;
    this.masteredBuffer = mastered;
    this.originalLufs = originalLufs;
    this.masteredLufs = masteredLufs;
    this.pausedOffsetSec = Math.min(offset, this.durationSec);
    if (wasPlaying) {
      void this.play(this.pausedOffsetSec);
    }
  }

  async play(offsetSec?: number): Promise<void> {
    if (!this.originalBuffer || !this.masteredBuffer) return;
    if (this.ctx.state === "suspended") {
      await this.ctx.resume();
    }
    this.stopSources();

    const dur = this.durationSec;
    const offset = offsetSec !== undefined ? Math.min(Math.max(0, offsetSec), dur) : this.pausedOffsetSec;

    const origSrc = this.ctx.createBufferSource();
    const mastSrc = this.ctx.createBufferSource();
    origSrc.buffer = this.originalBuffer;
    mastSrc.buffer = this.masteredBuffer;
    origSrc.loop = this.loop;
    mastSrc.loop = this.loop;

    const origGain = this.ctx.createGain();
    const mastGain = this.ctx.createGain();
    const now = this.ctx.currentTime;
    const { aGain, bGain } = this.targetGains();
    origGain.gain.setValueAtTime(aGain, now);
    mastGain.gain.setValueAtTime(bGain, now);

    origSrc.connect(origGain);
    mastSrc.connect(mastGain);
    origGain.connect(this.ctx.destination);
    mastGain.connect(this.ctx.destination);

    origSrc.onended = () => {
      if (!this.loop && this.originalSource === origSrc) {
        this.playing = false;
        this.pausedOffsetSec = 0;
      }
    };

    origSrc.start(now, offset);
    mastSrc.start(now, offset);

    this.originalSource = origSrc;
    this.masteredSource = mastSrc;
    this.originalGain = origGain;
    this.masteredGain = mastGain;
    this.startedAtCtxTime = now;
    this.pausedOffsetSec = offset;
    this.playing = true;
  }

  pause(): void {
    if (!this.playing) return;
    this.pausedOffsetSec = this.getPositionSec();
    this.stopSources();
    this.playing = false;
  }

  setMode(mode: ABMode): void {
    this.mode = mode;
    this.scheduleCrossfade();
  }

  setBypassAll(enabled: boolean): void {
    this.bypassAll = enabled;
    this.scheduleCrossfade();
  }

  setLoudnessMatch(enabled: boolean): void {
    this.loudnessMatch = enabled;
    this.scheduleCrossfade();
  }

  setLoop(enabled: boolean): void {
    this.loop = enabled;
    if (this.originalSource) this.originalSource.loop = enabled;
    if (this.masteredSource) this.masteredSource.loop = enabled;
  }

  dispose(): void {
    this.stopSources();
    this.playing = false;
    void this.ctx.close();
  }

  private targetGains(): { aGain: number; bGain: number } {
    if (this.bypassAll) {
      // Overall Bypass: exact untouched Original at unity gain (1.0), zero loudness match
      return { aGain: 1.0, bGain: 0 };
    }
    if (this.mode === "A") {
      const aGain = this.loudnessMatch
        ? computeLoudnessMatchGain(this.originalLufs, this.masteredLufs)
        : 1.0;
      return { aGain, bGain: 0 };
    }
    return { aGain: 0, bGain: 1 };
  }

  private scheduleCrossfade(): void {
    if (!this.originalGain || !this.masteredGain) return;
    const now = this.ctx.currentTime;
    const { aGain, bGain } = this.targetGains();

    this.originalGain.gain.cancelScheduledValues(now);
    this.masteredGain.gain.cancelScheduledValues(now);
    this.originalGain.gain.setValueAtTime(this.originalGain.gain.value, now);
    this.masteredGain.gain.setValueAtTime(this.masteredGain.gain.value, now);
    this.originalGain.gain.linearRampToValueAtTime(aGain, now + CROSSFADE_SEC);
    this.masteredGain.gain.linearRampToValueAtTime(bGain, now + CROSSFADE_SEC);
  }

  private stopSources(): void {
    for (const src of [this.originalSource, this.masteredSource]) {
      if (src) {
        try {
          src.stop();
        } catch {
          // Source may already be stopped
        }
        src.disconnect();
      }
    }
    this.originalGain?.disconnect();
    this.masteredGain?.disconnect();
    this.originalSource = null;
    this.masteredSource = null;
    this.originalGain = null;
    this.masteredGain = null;
  }
}
