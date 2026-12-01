import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { courseApi, uploadLessons } from "@/lib/api"
import type { Course } from "@/lib/types"
import { UploadDialog } from "@/components/upload-dialog"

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
    courseApi: { createSection: vi.fn() },
    uploadLessons: vi.fn(),
  }
})

const course: Course = {
  id: "c1",
  title: "CS50",
  description: null,
  sections: [{ id: "s1", title: "Memory", position: 0, lessons: [] }],
}

function fileInput(): HTMLInputElement {
  const input = document.querySelector('input[type="file"]')
  if (!input) throw new Error("file input not found")
  return input as HTMLInputElement
}

describe("UploadDialog", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("reviews selected files with a derived lesson title", async () => {
    const user = userEvent.setup()
    render(<UploadDialog course={course} open onOpenChange={vi.fn()} onUploaded={vi.fn()} />)

    await user.upload(fileInput(), new File(["1\n00:00:01,000 --> 00:00:02,000\nhi"], "intro_to_memory.srt"))

    expect(await screen.findByDisplayValue("intro to memory")).toBeInTheDocument()
    expect(screen.getByText(/intro_to_memory\.srt/)).toBeInTheDocument()
  })

  it("rejects unsupported files on the client", async () => {
    const user = userEvent.setup({ applyAccept: false })
    render(<UploadDialog course={course} open onOpenChange={vi.fn()} onUploaded={vi.fn()} />)

    await user.upload(fileInput(), new File(["hello"], "notes.txt"))

    expect(await screen.findByRole("alert")).toHaveTextContent("not an SRT or VTT")
  })

  it("starts ingestion with a matching manifest", async () => {
    const user = userEvent.setup()
    const onUploaded = vi.fn()
    vi.mocked(uploadLessons).mockResolvedValue({
      jobs: [
        {
          id: "job-1",
          lesson_id: "lesson-1",
          status: "queued",
          progress_percent: 0,
          attempts: 0,
          max_attempts: 3,
          error_message: null,
          updated_at: new Date().toISOString(),
        },
      ],
      reused: 0,
    })
    render(<UploadDialog course={course} open onOpenChange={vi.fn()} onUploaded={onUploaded} />)

    await user.upload(
      fileInput(),
      new File(["1\n00:00:01,000 --> 00:00:02,000\nhi"], "lecture_one.srt"),
    )
    await user.click(await screen.findByRole("button", { name: /Start ingestion/ }))

    await waitFor(() => expect(onUploaded).toHaveBeenCalledTimes(1))
    expect(vi.mocked(uploadLessons)).toHaveBeenCalledWith(
      "c1",
      [expect.any(File)],
      [{ section_id: "s1", title: "lecture one", position: 0 }],
      expect.any(Function),
    )
    expect(courseApi.createSection).not.toHaveBeenCalled()
  })
})
