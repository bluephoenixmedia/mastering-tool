import { describe, expect, it, vi } from "vitest";
import { ABAudioPlayer, computeLoudnessMatchGain } from "./abPlayer";

function createMockAudioContext() {
  const sources: Array<{
    buffer: unknown;
    loop: boolean;
    connect: ReturnType<typeof vi.fn>;
    start: ReturnType<typeof vi.fn>;
    stop: ReturnType<typeof vi.fn>;
    disconnect: ReturnType<typeof vi.fn>;
    onended: (() => void) | null;
  }> = [];

  const gains: Array<{
    gain: {
      value: number;
      cancelScheduledValues: ReturnType<typeof vi.fn>;
      setValueAtTime: ReturnType<typeof vi.fn>;
      linearRampToValueAtTime: ReturnType<typeof vi.fn>;
    };
    connect: ReturnType<typeof vi.fn>;
    disconnect: ReturnType<typeof vi.fn>;
  }> = [];

  const ctx = {
    currentTime: 10.0,
    state: "running",
    destination: {},
    resume: vi.fn().mockResolvedValue(undefined),
    close: vi.fn().mockResolvedValue(undefined),
    createBufferSource: vi.fn(() => {
      const src = {
        buffer: null,
        loop: false,
        connect: vi.fn(),
        start: vi.fn(),
        stop: vi.fn(),
        disconnect: vi.fn(),
        onended: null as (() => void) | null,
      };
      sources.push(src);
      return src;
    }),
    createGain: vi.fn(() => {
      const node = {
        gain: {
          value: 1,
          cancelScheduledValues: vi.fn(),
          setValueAtTime: vi.fn(),
          linearRampToValueAtTime: vi.fn(),
        },
        connect: vi.fn(),
        disconnect: vi.fn(),
      };
      gains.push(node);
      return node;
    }),
  };

  return { ctx: ctx as unknown as AudioContext, sources, gains };
}

describe("computeLoudnessMatchGain", () => {
  it("computes linear gain matching Original LUFS to Mastered LUFS", () => {
    // +6 dB boost -> ~1.995x linear gain
    expect(computeLoudnessMatchGain(-20.0, -14.0)).toBeCloseTo(10 ** (6 / 20), 4);
    expect(computeLoudnessMatchGain(-14.0, -14.0)).toBeCloseTo(1.0, 5);
    expect(computeLoudnessMatchGain(null, -14.0)).toBe(1.0);
    expect(computeLoudnessMatchGain(-20.0, null)).toBe(1.0);
  });
});

describe("ABAudioPlayer", () => {
  it("starts Original and Mastered buffers on exact same AudioContext.currentTime", async () => {
    const { ctx, sources, gains } = createMockAudioContext();
    const player = new ABAudioPlayer(ctx);
    const origBuf = { duration: 30.0 } as AudioBuffer;
    const mastBuf = { duration: 30.0 } as AudioBuffer;

    player.setBuffers(origBuf, mastBuf, -20.0, -14.0);
    await player.play();

    expect(sources).toHaveLength(2);
    expect(sources[0].start).toHaveBeenCalledTimes(1);
    expect(sources[1].start).toHaveBeenCalledTimes(1);
    // Exact same start timestamp & offset for sample-aligned playback
    expect(sources[0].start.mock.calls[0]).toEqual(sources[1].start.mock.calls[0]);
    // Default mode is "B" (Mastered)
    expect(gains[0].gain.setValueAtTime).toHaveBeenCalledWith(0, 10.0);
    expect(gains[1].gain.setValueAtTime).toHaveBeenCalledWith(1, 10.0);
  });

  it("crossfades over 15ms between A and B and applies loudness-match gain when ON", async () => {
    const { ctx, gains } = createMockAudioContext();
    const player = new ABAudioPlayer(ctx);
    player.setBuffers({ duration: 30 } as AudioBuffer, { duration: 30 } as AudioBuffer, -20.0, -14.0);
    await player.play();

    const expectedMatchGain = computeLoudnessMatchGain(-20.0, -14.0);
    player.setMode("A");

    expect(gains[0].gain.linearRampToValueAtTime).toHaveBeenLastCalledWith(
      expectedMatchGain,
      10.015
    );
    expect(gains[1].gain.linearRampToValueAtTime).toHaveBeenLastCalledWith(0, 10.015);

    // Turning loudness match OFF drops Original gain back to unity (1.0)
    player.setLoudnessMatch(false);
    expect(gains[0].gain.linearRampToValueAtTime).toHaveBeenLastCalledWith(1, 10.015);
  });

  it("Bypass All plays exact untouched Original at unity gain (1.0) even in mode B with loudness match ON", async () => {
    const { ctx, gains } = createMockAudioContext();
    const player = new ABAudioPlayer(ctx);
    player.setBuffers({ duration: 30 } as AudioBuffer, { duration: 30 } as AudioBuffer, -20.0, -14.0);
    await player.play();

    // Currently mode B with loudnessMatch ON
    player.setBypassAll(true);
    expect(gains[0].gain.linearRampToValueAtTime).toHaveBeenLastCalledWith(1, 10.015);
    expect(gains[1].gain.linearRampToValueAtTime).toHaveBeenLastCalledWith(0, 10.015);

    // Turning Bypass All OFF returns to mode B (Mastered = 1, Original = 0)
    player.setBypassAll(false);
    expect(gains[0].gain.linearRampToValueAtTime).toHaveBeenLastCalledWith(0, 10.015);
    expect(gains[1].gain.linearRampToValueAtTime).toHaveBeenLastCalledWith(1, 10.015);
  });
});
