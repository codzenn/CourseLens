# CourseLens Backend API

The versioned API is served under `/api/v1`; interactive OpenAPI is available at
`/api/v1/docs`. Success responses use `{"data": ...}` and errors use
`{"error":{"code":"...","message":"...","details":[]}}`.

## Authentication and ownership

Every `/api/v1` resource endpoint requires `Authorization: Bearer <token>`.
Configure `API_BEARER_TOKEN` and `API_OWNER_ID`; when either is missing, protected
requests fail closed. This milestone implements a **single-owner deployment
principal**, not a multi-user identity provider. Course, upload, conversation,
and message queries are constrained to that principal's owner ID. Course UUIDs
are identifiers, never authorization.

The ownership migration leaves legacy `courses.owner_id` values `NULL`, so
existing courses are intentionally inaccessible through the API until an
administrator assigns each one to the correct owner. Do not assign all existing
courses blindly in a multi-owner environment. Before any public exposure,
replace the single shared token with a real identity provider, map authenticated
subject IDs to owner IDs, and backfill ownership under an audited policy. The
included single-owner bearer configuration is for local/private single-tenant
use only.

## Course and section management

- `POST /api/v1/courses`: create a course and optional initial sections.
- `GET /api/v1/courses`: list only the authenticated owner's courses.
- `GET /api/v1/courses/{course_id}`: return course, section, and lesson metadata.
- `PATCH /api/v1/courses/{course_id}`: update title and/or description.
- `DELETE /api/v1/courses/{course_id}`: delete the owned course and dependent data.
- `POST /api/v1/courses/{course_id}/sections`: create an ordered section.
- `PATCH` and `DELETE /api/v1/courses/{course_id}/sections/{section_id}`:
  maintain section organization.
- `PATCH` and `DELETE /api/v1/courses/{course_id}/lessons/{lesson_id}`:
  update lesson titles/positions/section placement or delete a lesson. A lesson
  with active ingestion cannot be deleted.

## Subtitle upload and jobs

`POST /api/v1/courses/{course_id}/lessons/uploads` accepts multipart form data:

- `files`: one or more UTF-8 `.srt` or `.vtt` files.
- `manifest`: JSON with one lesson descriptor per file:

```json
{
  "lessons": [
    {
      "section_id": "00000000-0000-4000-8000-000000000002",
      "title": "Cell Membrane",
      "position": 0
    }
  ]
}
```

Default limits are 5 MB per file, 20 MB per batch, and 10 files. File names are
reduced to printable basenames; they are metadata only and never filesystem
paths. Validated content is SHA-256 deduplicated per course. Each unique file
creates one lesson and one database-backed job; the background work reuses the
existing parser, chunker, Qwen embedder, and atomic lesson ingestion service.
Source payloads are cleared after success and retained for retry after failure.

Poll `GET /api/v1/courses/{course_id}/ingestion-jobs/{job_id}` for status and
progress. Retry a failed job with
`POST /api/v1/courses/{course_id}/ingestion-jobs/{job_id}/retry`. The initial
worker uses FastAPI background tasks (no external queue); job state and payloads
are persisted in PostgreSQL, but a process crash can leave a job queued or
processing until manually retried. Processing jobs with no progress for 30
minutes can be retried. Deployments needing automatic crash recovery
or multiple independent workers should move processing to a dedicated database
poller/worker before scaling out.

## Chat and streaming

- `POST /api/v1/courses/{course_id}/chat`: asks a course-scoped question, with
  optional `lesson_id` and `conversation_id`. The first request creates the
  conversation. User and assistant messages are persisted after answer
  generation succeeds.
- `GET /api/v1/conversations/{conversation_id}`: returns owned conversation
  metadata.
- `GET /api/v1/conversations/{conversation_id}/messages`: returns persisted
  messages and verified answer payloads.
- `POST /api/v1/courses/{course_id}/chat/stream`: returns Server-Sent Events:
  `status`, a complete citation-validated `answer`, final verified `citations`,
  then `done`. On errors it emits `error`; no citations are sent unless answer
  validation succeeded. The response is intentionally not token-delta streamed:
  the current structured-output provider must finish and the backend must
  validate citations before releasing answer text.

Answers use the existing retrieval and RAG services, preserve course/lesson
filters, and include database-resolved lesson names and millisecond timestamps.
Verified sources include the retrieved transcript excerpt used to support the
answer, along with lesson, section, and timestamp metadata.

## Operations and tests

Apply Alembic migrations before starting the API:

```bash
cd backend
uv run --frozen alembic upgrade head
uv run --frozen --group dev uvicorn app.main:app --reload
```

Use the configured API bearer token for requests. The existing PostgreSQL
integration-test requirements still apply; tests using API dependency overrides
do not prove PostgreSQL behavior. The background task runner is process-local
and intended for an initial single-process deployment.
