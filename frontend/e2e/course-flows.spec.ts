import { expect, test } from "@playwright/test";
import type { Route } from "@playwright/test";

const courseId = "00000000-0000-4000-8000-000000000001";
const sectionId = "00000000-0000-4000-8000-000000000002";
const lessonId = "00000000-0000-4000-8000-000000000003";
const chunkId = "00000000-0000-4000-8000-000000000004";
const jobId = "00000000-0000-4000-8000-000000000005";
const conversationId = "00000000-0000-4000-8000-000000000006";

function courseFixture(title = "Foundations of Biology") {
  return {
    id: courseId,
    title,
    description: "A course about cells and living systems.",
    sections: [
      {
        id: sectionId,
        title: "Cell structure",
        position: 0,
        lessons: [
          {
            id: lessonId,
            title: "Transport across membranes",
            position: 0,
            original_filename: "transport.srt",
            source_format: "srt",
            duration_ms: 60_000,
          },
        ],
      },
    ],
  };
}

async function json(route: Route, data: unknown, status = 200) {
  await route.fulfill({
    status,
    contentType: "application/json",
    body: JSON.stringify({ data }),
  });
}

test("creates a course and opens its workspace", async ({ page }) => {
  let created = courseFixture();
  await page.route("**/api/backend/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace(/^\/api\/backend/, "");
    if (path.endsWith("/courses") && request.method() === "GET") {
      await json(route, []);
      return;
    }
    if (path.endsWith("/courses") && request.method() === "POST") {
      const body = request.postDataJSON() as {
        title: string;
        description: string | null;
        sections: Array<{ title: string; position: number }>;
      };
      created = {
        ...created,
        title: body.title,
        description: body.description ?? "",
        sections: body.sections.map((section) => ({
          id: sectionId,
          ...section,
          lessons: [],
        })),
      };
      await json(route, created, 201);
      return;
    }
    if (path === `/api/v1/courses/${courseId}`) {
      await json(route, created);
      return;
    }
    await route.fulfill({ status: 404, contentType: "application/json", body: JSON.stringify({ error: { code: "not_found", message: "Not found.", details: [] } }) });
  });

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Course library", exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Create course" }).first().click();
  await page.getByLabel("Course name").fill("Foundations of Biology");
  await page.getByLabel("Description").fill("A course about cells and living systems.");
  await page.getByLabel("First section").fill("Cell structure");
  await page.getByRole("button", { name: "Create course" }).last().click();

  await expect(page.getByRole("heading", { name: "Foundations of Biology" })).toBeVisible();
  await expect(page.getByText("Cell structure", { exact: true })).toBeVisible();
});

test("keeps the course library usable at a mobile viewport", async ({ page }) => {
  const course = courseFixture();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route("**/api/backend/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace(/^\/api\/backend/, "");
    if (path === "/api/v1/courses" && request.method() === "GET") {
      await json(route, [{ id: courseId, title: course.title, description: course.description }]);
      return;
    }
    if (path === `/api/v1/courses/${courseId}`) {
      await json(route, course);
      return;
    }
    await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });

  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Course library", exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: /Foundations of Biology/ })).toBeVisible();
  const documentWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(documentWidth).toBeLessThanOrEqual(390);

  await page.goto(`/courses/${courseId}/chat`);
  await expect(page.getByRole("textbox", { name: "Ask a question about this course" })).toBeVisible();
  const chatWidth = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(chatWidth).toBeLessThanOrEqual(390);
});

test("accepts an SRT upload and displays its indexing job", async ({ page }) => {
  const course = courseFixture();
  await page.route("**/api/backend/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace(/^\/api\/backend/, "");
    if (path === `/api/v1/courses/${courseId}` && request.method() === "GET") {
      await json(route, course);
      return;
    }
    if (path === `/api/v1/courses/${courseId}/lessons/uploads`) {
      await json(route, {
        reused: 0,
        jobs: [{
          id: jobId,
          lesson_id: lessonId,
          status: "queued",
          progress_percent: 0,
          attempts: 0,
          max_attempts: 3,
          error_message: null,
          updated_at: new Date().toISOString(),
        }],
      }, 202);
      return;
    }
    await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });

  await page.goto(`/courses/${courseId}`);
  await page.locator('input[type="file"]').setInputFiles({
    name: "transport.srt",
    mimeType: "application/x-subrip",
    buffer: Buffer.from("1\n00:00:00,000 --> 00:00:02,000\nThe membrane controls transport.\n"),
  });
  await expect(page.getByLabel("Lesson title for transport.srt")).toHaveValue("transport");
  await page.getByRole("button", { name: "Upload 1 lesson" }).click();

  await expect(page.getByRole("heading", { name: "Indexing progress" })).toBeVisible();
  await expect(page.getByText("Queued", { exact: true })).toBeVisible();
});

test("renders streamed course answers with verified citation excerpts", async ({ page }) => {
  const course = courseFixture();
  const source = {
    chunk_id: chunkId,
    course_id: courseId,
    course_title: course.title,
    section_id: sectionId,
    section_title: "Cell structure",
    lesson_id: lessonId,
    lesson_title: "Transport across membranes",
    start_ms: 12_000,
    end_ms: 18_000,
    source_cue_sequences: [2, 3],
    chunk_metadata: {},
    excerpt: "The membrane regulates which substances can cross the cell boundary.",
  };
  const answer = {
    answer: "The cell membrane regulates what enters and leaves the cell.",
    sources: [source],
    sections: [],
    abstained: false,
  };
  await page.route("**/api/backend/api/v1/**", async (route) => {
    const request = route.request();
    const path = new URL(request.url()).pathname.replace(/^\/api\/backend/, "");
    if (path === `/api/v1/courses/${courseId}`) {
      await json(route, course);
      return;
    }
    if (path === `/api/v1/courses/${courseId}/chat/stream`) {
      await route.fulfill({
        status: 200,
        contentType: "text/event-stream",
        body: [
          'event: status\ndata: {"status":"generating"}\n\n',
          `event: answer\ndata: ${JSON.stringify({ conversation_id: conversationId, answer })}\n\n`,
          `event: citations\ndata: ${JSON.stringify([source])}\n\n`,
          "event: done\ndata: {}\n\n",
        ].join(""),
      });
      return;
    }
    await route.fulfill({ status: 404, contentType: "application/json", body: "{}" });
  });

  await page.goto(`/courses/${courseId}/chat`);
  const input = page.getByRole("textbox", { name: "Ask a question about this course" });
  await input.fill("How does the membrane regulate transport?");
  await input.press("Enter");

  await expect(page.getByText(answer.answer, { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Verified lesson sources" }).getByText("Transport across membranes", { exact: true })).toBeVisible();
  await expect(page.getByText("00:00:12–00:00:18")).toBeVisible();
  await expect(page.getByText(/The membrane regulates which substances/)).toBeVisible();
});
