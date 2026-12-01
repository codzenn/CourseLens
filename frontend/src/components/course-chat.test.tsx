import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { courseApi, streamChat } from "@/lib/api"
import type { Course } from "@/lib/types"
import { CourseChat } from "@/components/course-chat"

const replace = vi.fn()

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: vi.fn(), refresh: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}))

vi.mock("@/lib/api", () => {
  class ApiError extends Error {
    constructor(
      message: string,
      readonly status: number,
      readonly code: string,
    ) {
      super(message)
      this.name = "ApiError"
    }
  }
  return {
    ApiError,
    courseApi: { getCourse: vi.fn(), getMessages: vi.fn() },
    streamChat: vi.fn(),
    uploadLessons: vi.fn(),
  }
})

const course: Course = {
  id: "c1",
  title: "CS50",
  description: null,
  sections: [
    {
      id: "s1",
      title: "Memory",
      position: 0,
      lessons: [
        {
          id: "l1",
          title: "Lecture 4 · Pointers",
          position: 0,
          original_filename: "lec4.srt",
          source_format: "srt",
          duration_ms: 1000,
        },
      ],
    },
  ],
}

describe("CourseChat", () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(courseApi.getCourse).mockResolvedValue(course)
    vi.mocked(courseApi.getMessages).mockResolvedValue([])
  })

  it("streams a question and renders the cited answer", async () => {
    const user = userEvent.setup()
    vi.mocked(streamChat).mockImplementation(async (_courseId, input, onStatus) => {
      onStatus("generating")
      return {
        conversation_id: "conv-1",
        answer: {
          answer: "A pointer stores an address whose type governs pointer arithmetic.",
          abstained: false,
          sections: [],
          sources: [
            {
              chunk_id: "chunk-1",
              course_id: "c1",
              course_title: "CS50",
              section_id: "s1",
              section_title: "Memory",
              lesson_id: "l1",
              lesson_title: "Lecture 4 · Pointers",
              start_ms: 42_000,
              end_ms: 68_000,
              source_cue_sequences: [1],
              chunk_metadata: {},
              excerpt: "the type decides how far we move",
            },
          ],
        },
      }
    })

    render(<CourseChat courseId="c1" />)
    await screen.findByRole("heading", { name: "CS50" })

    await user.type(
      screen.getByLabelText(/Ask a question about CS50/),
      "Why does a pointer need a type?",
    )
    await user.click(screen.getByRole("button", { name: /Send question/ }))

    expect(await screen.findByText(/A pointer stores an address/)).toBeInTheDocument()
    expect(screen.getAllByText("Lecture 4 · Pointers").length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText("00:00:42 – 00:01:08")).toBeInTheDocument()
    expect(screen.getByText(/the type decides how far we move/)).toBeInTheDocument()
    expect(vi.mocked(streamChat)).toHaveBeenCalledWith(
      "c1",
      { query: "Why does a pointer need a type?", lesson_id: null, conversation_id: null },
      expect.any(Function),
    )
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/courses/c1/chat?c=conv-1", { scroll: false }))
  })

  it("shows a recoverable error when the answer stream fails", async () => {
    const user = userEvent.setup()
    vi.mocked(streamChat).mockRejectedValue(new Error("network"))

    render(<CourseChat courseId="c1" />)
    await screen.findByRole("heading", { name: "CS50" })

    await user.type(screen.getByLabelText(/Ask a question about CS50/), "Hello?")
    await user.click(screen.getByRole("button", { name: /Send question/ }))

    expect(await screen.findByText(/could not be generated/i)).toBeInTheDocument()
    expect(screen.getByRole("button", { name: /Try again/ })).toBeInTheDocument()
  })
})
