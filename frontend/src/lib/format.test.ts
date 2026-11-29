import { describe, expect, it } from "vitest";
import {
  excerptFromText,
  formatBytes,
  formatDuration,
  formatTimestamp,
  validateSubtitleFiles,
} from "@/lib/format";

describe("formatTimestamp", () => {
  it("formats millisecond timestamps without wrapping long lessons", () => {
    expect(formatTimestamp(0)).toBe("00:00:00");
    expect(formatTimestamp(90_061_999)).toBe("25:01:01");
  });

  it("rejects invalid timestamps instead of presenting a misleading citation", () => {
    expect(() => formatTimestamp(-1)).toThrow(RangeError);
    expect(() => formatTimestamp(Number.NaN)).toThrow(RangeError);
  });
});

describe("subtitle upload validation", () => {
  it("accepts supported subtitle files within the documented limits", () => {
    const file = new File(["subtitle content"], "lesson.srt", { type: "text/plain" });
    expect(validateSubtitleFiles([file])).toBeNull();
  });

  it("rejects unsupported extensions and per-file size violations", () => {
    expect(validateSubtitleFiles([new File(["x"], "notes.txt")])).toContain("not an SRT or VTT");
    const tooLarge = new File([new Uint8Array(5_000_001)], "large.vtt");
    expect(validateSubtitleFiles([tooLarge])).toContain("exceeds the 5 MB");
  });
});

describe("display helpers", () => {
  it("formats durations, sizes, and excerpt boundaries", () => {
    expect(formatDuration(null)).toBe("Duration pending");
    expect(formatDuration(3_600_000)).toBe("01:00:00");
    expect(formatBytes(45_000)).toBe("45 KB");
    expect(excerptFromText("  a   transcript\nexcerpt  ")).toBe("a transcript excerpt");
    expect(excerptFromText("0123456789", 6)).toBe("012345…");
  });
});
