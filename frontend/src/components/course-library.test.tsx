import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"

import { courseApi } from "@/lib/api"
import { CourseLibrary } from "@/components/course-library"

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }),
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
    courseApi: {
      listCourses: vi.fn(),
      getCourse: vi.fn(),
      createCourse: vi.fn(),
    },
    uploadLessons: vi.fn(),
    streamChat: vi.fn(),
  }
})

const mocked = vi.mocked(courseApi)

describe("CourseLibrary", () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it("lists courses with section and lesson counts", async () => {
    mocked.listCourses.mockResolvedValue([
      { id: "c1", title: "Biology 101", description: "First-year lectures" },
      { id: "c2", title: "Systems Design", description: null },
    ])
    mocked.getCourse.mockImplementation(async (id: string) =>
      id === "c1"
        ? {
            id: "c1",
            title: "Biology 101",
            description: "First-year lectures",
            sections: [
              {
                id: "s1",
                title: "Cells",
                position: 0,
                lessons: [
                  { id: "l1", title: "Cell structure", position: 0, original_filename: "a.srt", source_format: "srt", duration_ms: 1000 },
                ],
              },
            ],
          }
        : { id: "c2", title: "Systems Design", description: null, sections: [] },
    )

    render(<CourseLibrary />)

    expect(await screen.findByText("Biology 101")).toBeInTheDocument()
    expect(screen.getByText("Systems Design")).toBeInTheDocument()
    expect(screen.getByText("1 section")).toBeInTheDocument()
    expect(screen.getByText("1 lesson")).toBeInTheDocument()
  })

  it("filters courses by the search query", async () => {
    const user = userEvent.setup()
    mocked.listCourses.mockResolvedValue([
      { id: "c1", title: "Biology 101", description: null },
      { id: "c2", title: "Systems Design", description: null },
    ])
    mocked.getCourse.mockResolvedValue({
      id: "c1",
      title: "Biology 101",
      description: null,
      sections: [],
    })

    render(<CourseLibrary />)
    await screen.findByText("Biology 101")

    await user.type(screen.getByLabelText("Search courses"), "systems")

    await waitFor(() => expect(screen.queryByText("Biology 101")).not.toBeInTheDocument())
    expect(screen.getByText("Systems Design")).toBeInTheDocument()
  })

  it("shows an empty state when there are no courses", async () => {
    mocked.listCourses.mockResolvedValue([])
    render(<CourseLibrary />)
    expect(await screen.findByText("No courses yet")).toBeInTheDocument()
  })

  it("shows an error state that can retry", async () => {
    const user = userEvent.setup()
    mocked.listCourses.mockRejectedValueOnce(new Error("boom"))
    mocked.listCourses.mockResolvedValueOnce([])

    render(<CourseLibrary />)
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load your courses.")

    await user.click(screen.getByRole("button", { name: /Try again/ }))
    expect(await screen.findByText("No courses yet")).toBeInTheDocument()
  })
})
