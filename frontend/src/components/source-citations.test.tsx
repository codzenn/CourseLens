import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { CitationList, SourceCitation } from "@/components/source-citations"
import type { SourceReference } from "@/lib/types"

const writeText = vi.fn().mockResolvedValue(undefined)

function makeSource(overrides: Partial<SourceReference> = {}): SourceReference {
  return {
    chunk_id: "chunk-1",
    course_id: "course-1",
    course_title: "CS50",
    section_id: "section-1",
    section_title: "Memory",
    lesson_id: "lesson-1",
    lesson_title: "Lecture 4 · Pointers",
    start_ms: 42_000,
    end_ms: 68_000,
    source_cue_sequences: [1, 2],
    chunk_metadata: {},
    excerpt: "A pointer does not just hold an address.",
    ...overrides,
  }
}

describe("SourceCitation", () => {
  beforeEach(() => {
    writeText.mockClear()
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    })
  })

  it("shows the lesson, section, timestamp range, and excerpt", () => {
    render(<SourceCitation source={makeSource()} index={1} />)
    expect(screen.getByText("Lecture 4 · Pointers")).toBeInTheDocument()
    expect(screen.getByText("Memory")).toBeInTheDocument()
    expect(screen.getByText("00:00:42 – 00:01:08")).toBeInTheDocument()
    expect(screen.getByText(/A pointer does not just hold an address/)).toBeInTheDocument()
  })

  it("copies the start timestamp when clicked", async () => {
    render(<SourceCitation source={makeSource()} index={1} />)
    fireEvent.click(screen.getByRole("button", { name: /00:00:42/ }))
    await waitFor(() => expect(writeText).toHaveBeenCalledWith("00:00:42"))
  })

  it("links to the video position only when metadata provides a valid url", () => {
    const { rerender } = render(<SourceCitation source={makeSource()} index={1} />)
    expect(screen.queryByRole("link")).not.toBeInTheDocument()

    rerender(
      <SourceCitation
        source={makeSource({ chunk_metadata: { video_url: "https://cdn.example.com/lec.mp4" } })}
        index={1}
      />,
    )
    const link = screen.getByRole("link", { name: /Open at 00:00:42/ })
    expect(link).toHaveAttribute("href", "https://cdn.example.com/lec.mp4#t=42")
  })
})

describe("CitationList", () => {
  it("numbers each source card", () => {
    render(
      <CitationList
        sources={[
          makeSource({ chunk_id: "a", lesson_title: "First" }),
          makeSource({ chunk_id: "b", lesson_title: "Second" }),
        ]}
      />,
    )
    expect(screen.getByText("1")).toBeInTheDocument()
    expect(screen.getByText("2")).toBeInTheDocument()
    expect(screen.getByText("First")).toBeInTheDocument()
    expect(screen.getByText("Second")).toBeInTheDocument()
  })

  it("renders nothing when there are no sources", () => {
    const { container } = render(<CitationList sources={[]} />)
    expect(container).toBeEmptyDOMElement()
  })
})
