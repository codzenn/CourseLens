import { describe, expect, it } from "vitest"

import {
  MAX_FILES,
  defaultLessonTitle,
  formatBytes,
  isAcceptedFile,
  validateFiles,
} from "@/lib/upload"

function makeFile(name: string, size = 128): File {
  return new File([new Uint8Array(size)], name, { type: "text/plain" })
}

describe("isAcceptedFile", () => {
  it("accepts only SRT and VTT files", () => {
    expect(isAcceptedFile("lecture-01.srt")).toBe(true)
    expect(isAcceptedFile("lecture-02.VTT")).toBe(true)
    expect(isAcceptedFile("notes.txt")).toBe(false)
    expect(isAcceptedFile("clip.mp4")).toBe(false)
  })
})

describe("defaultLessonTitle", () => {
  it("derives a readable title from the filename", () => {
    expect(defaultLessonTitle("intro_to_memory.srt")).toBe("intro to memory")
    expect(defaultLessonTitle("Lecture-01.vtt")).toBe("Lecture 01")
  })
})

describe("validateFiles", () => {
  it("accepts valid subtitle files", () => {
    const { accepted, errors } = validateFiles([makeFile("a.srt"), makeFile("b.vtt")])
    expect(errors).toHaveLength(0)
    expect(accepted).toHaveLength(2)
  })

  it("rejects unsupported extensions with a readable error", () => {
    const { accepted, errors } = validateFiles([makeFile("a.srt"), makeFile("b.txt")])
    expect(accepted).toHaveLength(1)
    expect(errors[0]).toContain("not an SRT or VTT")
  })

  it("enforces the file-count limit", () => {
    const files = Array.from({ length: MAX_FILES + 1 }, (_, index) => makeFile(`f${index}.srt`))
    const { accepted, errors } = validateFiles(files)
    expect(accepted).toHaveLength(0)
    expect(errors[0]).toContain(`up to ${MAX_FILES} files`)
  })

  it("formats byte sizes for display", () => {
    expect(formatBytes(512)).toBe("512 B")
    expect(formatBytes(2048)).toBe("2 KB")
    expect(formatBytes(3 * 1024 * 1024)).toBe("3.0 MB")
  })
})
