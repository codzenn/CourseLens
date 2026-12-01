import type {
  ApiEnvelope,
  ChatMessage,
  ChatResponse,
  Conversation,
  Course,
  CourseListItem,
  IngestionJob,
  Section,
  UploadBatch,
  Lesson,
} from "@/lib/types";

const API_ROOT = "/api/backend/api/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ErrorEnvelope = {
  error?: {
    code?: string;
    message?: string;
  };
};

async function throwResponseError(response: Response): Promise<never> {
  let payload: ErrorEnvelope;
  try {
    payload = (await response.json()) as ErrorEnvelope;
  } catch {
    throw new ApiError(
      `The server returned an unexpected response (${response.status}).`,
      response.status,
      "invalid_error_response",
    );
  }

  throw new ApiError(
    payload.error?.message ?? `Request failed (${response.status}).`,
    response.status,
    payload.error?.code ?? "request_failed",
  );
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  headers.set("Accept", "application/json");
  if (init?.body && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_ROOT}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (!response.ok) {
    return throwResponseError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }

  const payload = (await response.json()) as ApiEnvelope<T>;
  return payload.data;
}

export type ManifestLesson = {
  section_id: string;
  title: string;
  position: number;
};

export const courseApi = {
  listCourses: () => request<CourseListItem[]>("/courses?limit=100"),
  getCourse: (courseId: string) => request<Course>(`/courses/${courseId}`),
  createCourse: (input: {
    title: string;
    description: string | null;
    sections: Array<{ title: string; position: number }>;
  }) =>
    request<Course>("/courses", {
      method: "POST",
      body: JSON.stringify(input),
    }),
  updateCourse: (courseId: string, input: { title?: string; description?: string | null }) =>
    request<Course>(`/courses/${courseId}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  deleteCourse: (courseId: string) =>
    request<void>(`/courses/${courseId}`, { method: "DELETE" }),
  createSection: (courseId: string, input: { title: string; position: number }) =>
    request<Section>(`/courses/${courseId}/sections`, {
      method: "POST",
      body: JSON.stringify(input),
    }),
  updateSection: (
    courseId: string,
    sectionId: string,
    input: { title?: string; position?: number },
  ) =>
    request<Section>(`/courses/${courseId}/sections/${sectionId}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  deleteSection: (courseId: string, sectionId: string) =>
    request<void>(`/courses/${courseId}/sections/${sectionId}`, { method: "DELETE" }),
  updateLesson: (
    courseId: string,
    lessonId: string,
    input: { title?: string; position?: number; section_id?: string },
  ) =>
    request<Lesson>(`/courses/${courseId}/lessons/${lessonId}`, {
      method: "PATCH",
      body: JSON.stringify(input),
    }),
  deleteLesson: (courseId: string, lessonId: string) =>
    request<void>(`/courses/${courseId}/lessons/${lessonId}`, { method: "DELETE" }),
  getIngestionJob: (courseId: string, jobId: string) =>
    request<IngestionJob>(`/courses/${courseId}/ingestion-jobs/${jobId}`),
  retryIngestionJob: (courseId: string, jobId: string) =>
    request<IngestionJob>(`/courses/${courseId}/ingestion-jobs/${jobId}/retry`, {
      method: "POST",
    }),
  getMessages: (conversationId: string) =>
    request<ChatMessage[]>(`/conversations/${conversationId}/messages?limit=200`),
  getConversation: (conversationId: string) =>
    request<Conversation>(`/conversations/${conversationId}`),
};

/**
 * Upload subtitle files with progress reporting. Uses XMLHttpRequest because
 * fetch cannot surface upload progress. The manifest entry order must match the
 * file order.
 */
export function uploadLessons(
  courseId: string,
  files: File[],
  lessons: ManifestLesson[],
  onProgress?: (percent: number) => void,
): Promise<UploadBatch> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    for (const file of files) {
      form.append("files", file);
    }
    form.append("manifest", JSON.stringify({ lessons }));

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_ROOT}/courses/${courseId}/lessons/uploads`);
    xhr.setRequestHeader("Accept", "application/json");

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && onProgress) {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };

    xhr.onload = () => {
      let payload: unknown;
      try {
        payload = JSON.parse(xhr.responseText);
      } catch {
        reject(new ApiError("The server returned an unexpected response.", xhr.status, "invalid_error_response"));
        return;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve((payload as ApiEnvelope<UploadBatch>).data);
        return;
      }
      const envelope = payload as ErrorEnvelope;
      reject(
        new ApiError(
          envelope.error?.message ?? `Upload failed (${xhr.status}).`,
          xhr.status,
          envelope.error?.code ?? "upload_failed",
        ),
      );
    };

    xhr.onerror = () =>
      reject(new ApiError("The upload could not reach the CourseLens API.", 0, "network_error"));

    xhr.send(form);
  });
}

export async function streamChat(
  courseId: string,
  input: {
    query: string;
    lesson_id: string | null;
    conversation_id: string | null;
  },
  onStatus: (status: string) => void,
): Promise<ChatResponse> {
  const response = await fetch(`${API_ROOT}/courses/${courseId}/chat/stream`, {
    method: "POST",
    headers: { Accept: "text/event-stream", "Content-Type": "application/json" },
    body: JSON.stringify(input),
    cache: "no-store",
  });

  if (!response.ok) {
    return throwResponseError(response);
  }
  if (!response.body) {
    throw new ApiError("The server did not start an answer stream.", 502, "empty_stream");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  let finalAnswer: ChatResponse | undefined;
  let receivedCitations = false;
  let receivedDone = false;

  const processEvent = (rawEvent: string) => {
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of rawEvent.split(/\r?\n/)) {
      if (line.startsWith("event:")) {
        eventName = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trimStart());
      }
    }
    if (!dataLines.length) return;

    const data: unknown = JSON.parse(dataLines.join("\n"));
    if (eventName === "status" && typeof data === "object" && data !== null) {
      const status = (data as { status?: unknown }).status;
      if (typeof status === "string") onStatus(status);
    } else if (eventName === "answer") {
      finalAnswer = data as ChatResponse;
    } else if (eventName === "error") {
      const error = data as { message?: string; code?: string };
      throw new ApiError(
        error.message ?? "Unable to generate a grounded answer.",
        502,
        error.code ?? "answer_generation_failed",
      );
    } else if (eventName === "citations") {
      receivedCitations = true;
    } else if (eventName === "done") {
      receivedDone = true;
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      pending += decoder.decode(value, { stream: !done });
      const events = pending.split(/\r?\n\r?\n/);
      pending = events.pop() ?? "";
      for (const event of events) processEvent(event);
      if (done) break;
    }
    if (pending.trim()) processEvent(pending);
  } finally {
    reader.releaseLock();
  }

  if (!finalAnswer || !receivedCitations || !receivedDone) {
    throw new ApiError(
      "The answer stream ended before the verified answer and citations were complete.",
      502,
      "incomplete_answer_stream",
    );
  }
  return finalAnswer;
}
