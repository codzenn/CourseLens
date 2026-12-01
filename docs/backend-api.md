# CourseLens Backend API

The versioned API is served under `/api/v1`; interactive OpenAPI is available at
`/api/v1/docs`. Success responses use `{"data": ...}` and errors use
`{"error":{"code":"...","message":"...","details":[]}}`.

## Authentication and ownership

Every `/api/v1` resource endpoint requires an OIDC-signed bearer access token.
Set `OIDC_ISSUER`, `OIDC_AUDIENCE`, and `OIDC_JWKS_URL`; optionally configure
`OIDC_ALLOWED_ALGORITHMS` (asymmetric RSA/ECDSA only) and clock skew. The API
checks the signature, exact issuer, audience, expiration, and non-empty subject
against provider signing keys. A verified `(issuer, subject)` maps to a local
`users.id`. The API ignores request-supplied identity fields.

Course, section, lesson, upload-job, conversation, and message queries remain
scoped to the local user ID. Unknown and cross-owner resources return the same
not-found response. Course UUIDs are identifiers, never authorization.
Authenticated requests use PostgreSQL-backed fixed-window rate limits (defaults:
600 general, 30 chat, and 10 upload requests per minute per user). Add network
and edge limits at the ingress for your threat model.

The ownership migration adds local users and `NOT VALID` owner foreign keys.
Historical owner references are not rewritten or assumed to belong to the
first user; new writes are checked by PostgreSQL. Verify any legacy records
against trusted identity records and perform a reviewed, audited backfill before
making them available. Never map accounts based only on matching email.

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
creates one lesson and one database-backed job; a separately deployed polling
worker reuses the existing parser, chunker, Qwen embedder, and atomic lesson
ingestion service. Source payloads are cleared after success and retained for
retry after failure.

Poll `GET /api/v1/courses/{course_id}/ingestion-jobs/{job_id}` for status and
progress. Retry a failed job with
`POST /api/v1/courses/{course_id}/ingestion-jobs/{job_id}/retry`. PostgreSQL
acts as a durable queue; atomic claims allow multiple worker replicas. Jobs with
no progress for 30 minutes are recovered by the worker.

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

Apply Alembic migrations as a one-off controlled deployment step before
starting API replicas. For production Compose, follow
[`production-readiness.md`](./production-readiness.md).

```bash
cd backend
uv run --frozen alembic upgrade head
uv run --frozen --group dev uvicorn app.main:app --reload
```

Register the frontend redirect URI
`https://<frontend-host>/api/auth/callback/courselens-oidc` with the identity
provider. The frontend sends an API-audience access token to this API. The
PostgreSQL integration tests require an isolated, migrated PostgreSQL
17/pgvector 0.8.7 database; dependency-overridden API tests do not prove
database persistence.
