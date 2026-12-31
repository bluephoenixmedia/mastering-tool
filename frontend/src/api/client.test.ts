import { describe, expect, it, vi } from "vitest";
import { clampPreviewStartSec, uploadMasteringJob } from "./client";

describe("clampPreviewStartSec", () => {
  it("centers the 30s Preview Segment window around click position and clamps to bounds", () => {
    expect(clampPreviewStartSec(0.5, 120, 30)).toBe(45);
    expect(clampPreviewStartSec(0.0, 120, 30)).toBe(0);
    expect(clampPreviewStartSec(1.0, 120, 30)).toBe(90);
    expect(clampPreviewStartSec(0.5, 20, 30)).toBe(0);
  });
});

describe("uploadMasteringJob", () => {
  it("posts multipart upload to /api/jobs and surfaces server validation errors", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce({
      ok: false,
      status: 400,
      json: async () => ({ detail: "Only mono or 2-channel stereo audio is supported" }),
    });
    vi.stubGlobal("fetch", fetchMock);

    const file = new File([new Uint8Array([1, 2, 3])], "surround.wav", { type: "audio/wav" });
    await expect(uploadMasteringJob(file)).rejects.toThrow("stereo");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/jobs",
      expect.objectContaining({ method: "POST" })
    );
    vi.unstubAllGlobals();
  });
});
