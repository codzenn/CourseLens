import { expect, test, type Page, type Route } from "@playwright/test"

const COURSE_LIST = [
  { id: "c1", title: "CS50 Memory", description: "Pointers and memory in C." },
  { id: "c2", title: "Systems Design", description: null },
]

const COURSE_DETAIL = {
  id: "c1",
  title: "CS50 Memory",
  description: "Pointers and memory in C.",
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
          duration_ms: 3_600_000,
        },
      ],
    },
  ],
}

function json(route: Route, data: unknown, status = 200) {
  return route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify({ data }),
  })
}

/** Route the app's backend proxy to in-memory fixtures. */
async function mockBackend(page: Page) {
  await page.route("**/api/backend/api/v1/**", async (route) => {
    const url = new URL(route.request().url())
    const path = url.pathname

    if (path.endsWith("/courses") && route.request().method() === "GET") {
      return json(route, COURSE_LIST)
    }
    if (/\/courses\/c1$/.test(path)) {
      return json(route, COURSE_DETAIL)
    }
    if (/\/courses\/c2$/.test(path)) {
      return json(route, { id: "c2", title: "Systems Design", description: null, sections: [] })
    }
    if (path.endsWith("/chat/stream")) {
      const body = [
        'event: status\ndata: {"status":"generating"}\n\n',
        `event: answer\ndata: ${JSON.stringify({
          conversation_id: "conv-1",
          answer: {
            answer: "A pointer stores an address whose type governs pointer arithmetic.",
            abstained: false,
            sections: [],
            sources: [
              {
                chunk_id: "chunk-1",
                course_id: "c1",
                course_title: "CS50 Memory",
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
        })}\n\n`,
        'event: citations\ndata: [{"chunk_id":"chunk-1"}]\n\n',
        "event: done\ndata: {}\n\n",
      ].join("")
      return route.fulfill({ status: 200, contentType: "text/event-stream", body })
    }
    return json(route, null, 404)
  })
}

test.describe("course library", () => {
  test("lists courses with counts and filters by search", async ({ page }) => {
    await mockBackend(page)
    await page.goto("/library")

    await expect(page.getByRole("heading", { name: "Course library" })).toBeVisible()
    await expect(page.getByText("CS50 Memory")).toBeVisible()
    await expect(page.getByText("Systems Design")).toBeVisible()
    await expect(page.getByText("1 section")).toBeVisible()
    await expect(page.getByText("1 lesson")).toBeVisible()

    await page.getByLabel("Search courses").fill("systems")
    await expect(page.getByText("CS50 Memory")).toHaveCount(0)
    await expect(page.getByText("Systems Design")).toBeVisible()
  })

  test("shows an empty state when there are no courses", async ({ page }) => {
    await page.route(/\/api\/backend\/api\/v1\/courses\?/, (route) => json(route, []))
    await page.goto("/library")
    await expect(page.getByText("No courses yet")).toBeVisible()
  })
})

test.describe("course chat with citations", () => {
  test("asks a question and shows a timestamped source", async ({ page }) => {
    await mockBackend(page)
    await page.goto("/courses/c1/chat")

    await expect(page.getByRole("heading", { name: "CS50 Memory" })).toBeVisible()
    await page.getByLabel(/Ask a question about CS50 Memory/).fill("Why does a pointer need a type?")
    await page.getByRole("button", { name: "Send question" }).click()

    await expect(page.getByText(/A pointer stores an address/)).toBeVisible()
    await expect(page.getByText("00:00:42 – 00:01:08")).toBeVisible()
    await expect(page.getByText(/the type decides how far we move/)).toBeVisible()
  })

  test("stays usable on a mobile viewport", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    await mockBackend(page)
    await page.goto("/courses/c1/chat")

    await expect(page.getByRole("heading", { name: "CS50 Memory" })).toBeVisible()
    await expect(page.getByLabel(/Ask a question about CS50 Memory/)).toBeVisible()
    await expect(page.getByRole("button", { name: "New conversation" })).toBeVisible()
  })
})
