import { describe, expect, it } from "vitest"

import {
  formatDuration,
  formatTimestamp,
  formatTimestampRange,
  resolveVideoLink,
  toSeconds,
} from "@/lib/format"

describe("formatTimestamp", () => {
  it("renders HH:MM:SS with zero padding", () => {
    expect(formatTimestamp(0)).toBe("00:00:00")
    expect(formatTimestamp(5_000)).toBe("00:00:05")
    expect(formatTimestamp(3_723_000)).toBe("01:02:03")
  })

  it("treats invalid or negative values as zero", () => {
    expect(formatTimestamp(-1)).toBe("00:00:00")
    expect(formatTimestamp(Number.NaN)).toBe("00:00:00")
  })
})

describe("formatTimestampRange", () => {
  it("joins start and end with an en dash", () => {
    expect(formatTimestampRange(42_000, 68_000)).toBe("00:00:42 – 00:01:08")
  })
})

describe("formatDuration", () => {
  it("returns null for missing durations", () => {
    expect(formatDuration(null)).toBeNull()
    expect(formatDuration(0)).toBeNull()
  })

  it("formats minutes and hours readably", () => {
    expect(formatDuration(45_000)).toBe("45s")
    expect(formatDuration(724_000)).toBe("12m 04s")
    expect(formatDuration(3_780_000)).toBe("1h 03m")
  })
})

describe("resolveVideoLink", () => {
  it("deep-links an http(s) video url to the citation second", () => {
    const link = resolveVideoLink({ video_url: "https://cdn.example.com/lecture.mp4" }, 95_000)
    expect(link).toBe("https://cdn.example.com/lecture.mp4#t=95")
    expect(toSeconds(95_000)).toBe(95)
  })

  it("never invents a url when metadata has no usable link", () => {
    expect(resolveVideoLink({}, 1_000)).toBeNull()
    expect(resolveVideoLink({ video_url: "not a url" }, 1_000)).toBeNull()
    expect(resolveVideoLink({ video_url: "ftp://example.com/a.mp4" }, 1_000)).toBeNull()
  })
})
