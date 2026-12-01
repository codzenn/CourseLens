import { act, fireEvent, render, screen } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { CourseWorkspace } from "@/components/course-workspace"
import { courseApi } from "@/lib/api"
import type { Course, IngestionJob, Section } from "@/lib/types"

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
    courseApi: {
      getCourse: vi.fn(),
      getIngestionJob: vi.fn(),
      retryIngestionJob: vi.fn(),
      createSection: vi.fn(),
    },
  }
})

vi.mock("@/components/upload-dialog", () => ({
  UploadDialog: ({
    course,
    onUploaded,
  }: {
    course: Course
    onUploaded: (jobs: IngestionJob[], sections: Section[]) => void
  }) => (
    <button
      type="button"
      onClick={() =>
        onUploaded(
          [
            {
              id: "job-1",
              lesson_id: "lesson-1",
              status: "queued",
              progress_percent: 0,
              attempts: 0,
              max_attempts: 3,
              error_message: null,
              updated_at: "2026-01-01T00:00:00Z",
            },
          ],
          course.sections,
        )
      }
    >
      Queue transcript
    </button>
  ),
}))

const course: Course = {
  id: "course-1",
  title: "Biology",
  description: null,
  sections: [{ id: "section-1", title: "Cells", position: 0, lessons: [] }],
}

describe("CourseWorkspace ingestion polling", () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.mocked(courseApi.getCourse).mockResolvedValue(course)
    vi.mocked(courseApi.getIngestionJob).mockResolvedValue({
      id: "job-1",
      lesson_id: "lesson-1",
      status: "processing",
      progress_percent: 10,
      attempts: 1,
      max_attempts: 3,
      error_message: null,
      updated_at: "2026-01-01T00:00:00Z",
    })
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it("waits for the polling interval after each status response", async () => {
    await act(async () => {
      render(<CourseWorkspace courseId={course.id} />)
      await Promise.resolve()
    })

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "Queue transcript" }))
      await Promise.resolve()
      await Promise.resolve()
    })

    expect(courseApi.getIngestionJob).toHaveBeenCalledTimes(1)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1999)
    })
    expect(courseApi.getIngestionJob).toHaveBeenCalledTimes(1)

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1)
    })
    expect(courseApi.getIngestionJob).toHaveBeenCalledTimes(2)
  })
})
