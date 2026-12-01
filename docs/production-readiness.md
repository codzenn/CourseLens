# CourseLens production readiness

## Architecture

- **Web:** Next.js App Router, React, TypeScript, Tailwind CSS, Auth.js OIDC.
  Auth.js uses authorization code flow with PKCE/state/nonce. Its encrypted
  HttpOnly session cookie holds the API access token; the browser never receives
  the token through the session JSON. A same-origin Next.js route handler
  forwards authorized API requests.
- **API:** FastAPI, Pydantic v2, SQLAlchemy async, asyncpg, PostgreSQL 17,
  pgvector 0.8.7, Qwen3-Embedding-0.6B, and a configurable OpenAI generation
  provider.
- **Ingestion:** The API validates and persists uploaded SRT/VTT jobs and
  payloads in PostgreSQL. Separate workers atomically claim and process jobs;
  PostgreSQL is the durable queue. Embedding and chunk generation use existing
  services.
- **Retrieval and answers:** Course-filtered dense/lexical/hybrid retrieval,
  optional reranking/query transformation, bounded transcript context,
  structured generation, source-ID validation, and database-derived citation
  metadata.
- **Operations:** Alembic migrations run as a separate task, PostgreSQL-backed
  user rate limits, readiness/liveness endpoints, request metrics, and
  opt-in/redacted RAG traces.

## Authentication and authorization decisions

1. Configure one OIDC issuer and an API audience; the API verifies access-token
   signature, exact issuer, audience, expiration, and subject using a configured
   JWKS endpoint with certificate verification enabled and the certifi CA
   bundle. Only asymmetric RSA/ECDSA algorithms are allowed.
2. The backend maps `(issuer, sub)` to an internally generated UUID in `users`.
   It never trusts a `user_id` or `owner_id` supplied by a client.
3. Every course-specific route scopes course, section, lesson, job, conversation,
   and message access to that UUID. Cross-user lookups deliberately return
   not-found.
4. PostgreSQL rate limits are atomic across replicas. Defaults are 600 API, 30
   chat, and 10 upload requests per minute per user. Add ingress/IP limits,
   especially for unauthenticated OIDC endpoints.
5. The frontend proxy checks same-origin state-changing requests, bounds
   streamed request bodies, disables redirects to untrusted upstreams, and
   keeps credentials out of public `NEXT_PUBLIC_*` variables.
6. FastAPI does not enable permissive CORS. Production Compose keeps API and
   PostgreSQL on a private bridge network; only the frontend port is bound to
   loopback for an external TLS reverse proxy.
7. Filenames are sanitized metadata only; subtitle uploads are extension,
   UTF-8, parser, per-file, and per-batch validated. They are never downloaded
   from third-party course sites.
8. SQL uses SQLAlchemy expressions/parameters. Database exception responses
   are generic; ingestion failure messages returned to users are sanitized.
   The database engine has bounded configurable pooling and is disposed at
   application shutdown.

The migration adds a local `users` table and `NOT VALID` owner foreign keys.
This keeps migration safe when old owner UUIDs have no identity record while
enforcing references for new writes. Audit and backfill legacy course and
conversation ownership using trusted records before making those resources
available. Do not map identities by email alone.

## Configuration and deployment

1. Configure the OIDC provider to issue API access tokens whose `aud` contains
   the configured `OIDC_AUDIENCE`. Configure the frontend client to request
   that audience using the provider's expected `OIDC_AUDIENCE_PARAMETER`.
2. Register `https://<public-host>/api/auth/callback/courselens-oidc` at the
   identity provider. Restrict eligible accounts/groups in the identity
   provider.
3. Copy `.env.example` to `.env` and set strong database/OpenAI credentials,
   OIDC issuer/audience/JWKS URL, and PostgreSQL settings. Do not commit either
   file.
4. Copy `frontend/.env.production.example` to `frontend/.env.production`; set
   the canonical `AUTH_URL`, a unique secret from `openssl rand -base64 32`,
   OIDC client credentials, and audience. This file is separate so backend
   containers do not receive the OIDC client secret or Auth.js session secret.
5. Provision a TLS reverse proxy/load balancer in front of the loopback-bound
   web port. Configure its request-body limit at least as carefully as
   `API_PROXY_MAX_BODY_BYTES`; do not publish the API or PostgreSQL ports.
6. Build and apply migrations as an explicit deployment task, then start
   services:

   ```bash
   docker compose -f compose.production.yaml build
   docker compose -f compose.production.yaml up -d db
   docker compose -f compose.production.yaml --profile tools run --rm migrate
   docker compose -f compose.production.yaml up -d api worker web
   ```

   API replicas do not run migrations at startup. Back up PostgreSQL before
   migrations and rehearse upgrades against a restored copy.
7. Monitor `/health/live`, `/health/ready`, `/internal/metrics`, worker logs,
   database storage, and failed ingestion jobs. The metrics endpoint should
   remain private. Persistent volumes hold PostgreSQL data and the Hugging Face
   model cache; enable encrypted storage and tested backups in the host/cloud
   platform.

For local development, create `frontend/.env.local` from
`frontend/.env.local.example`, configure the backend `.env`, apply Alembic
migrations, then run the frontend and API as documented in their READMEs.

## CI and validation

GitHub Actions runs Ruff, backend tests against PostgreSQL 17/pgvector 0.8.7,
Alembic upgrade/schema checks, frontend typecheck/lint/unit/browser tests/build,
and both Docker builds. Database integration tests run with an ephemeral CI
database and rollback their test data. CI does not call external identity,
OpenAI, or model services.

Local verification on 2026-11-30:

- Backend Ruff passed; pytest reported **172 passed, 4 skipped**.
- The configured local PostgreSQL database reported migration `82f37c17d2ab`
  at head, and `alembic check` found no schema differences.
- A separate PostgreSQL 17/pgvector 0.8.7 integration run passed **2 tests**;
  its temporary database was stopped after testing.
- Frontend typecheck, ESLint, and Vitest passed (**11 tests**); Playwright
  passed (**4 tests**) and the Next.js production build succeeded.
- Production Compose validation and both backend and frontend Docker image
  builds succeeded. The Compose check used the example frontend production
  environment file temporarily; it was removed afterward.
- `uv audit --frozen --no-dev` found no known issues in 97 packages;
  `npm audit --omit=dev` found **0 vulnerabilities**.

GitHub Actions has not yet run. These local checks and mocked browser tests do
not verify a live OIDC provider, real OpenAI/Qwen inference, complete
multi-user isolation, or representative RAG quality. Do not interpret them as
a full production end-to-end/RAG evaluation.

## Limitations and production gates

- A real OIDC tenant/client and API audience must be provisioned and exercised
  before launch. The repository has cryptographic token-validation tests but
  cannot validate a provider configuration without its issuer and credentials.
- The frontend stores the provider access token only in its encrypted
  server-side Auth.js session cookie. Automatic access-token refresh is not
  implemented; configure an access-token lifetime
  consistent with the one-hour session and require reauthentication when the
  provider token expires.
- Real Qwen inference, real OpenAI generation, complete multi-user browser/API
  isolation, and the full upload-to-citation flow require configured external
  services and a production-like deployment test. Run these before launch.
- The RAG evaluation corpus is synthetic/small; there are no measured claims
  that hybrid retrieval or reranking improves answer quality on representative
  customer courses. Build manually adjudicated evaluations first.
- No independent LLM moderation provider is added. Query length/control
  characters, authentication, rate limiting, course-bound retrieval, context
  constraints, structured output, citation validation, and abstention are
  enforced, but prompt-injection detection and broad abuse moderation cannot be
  guaranteed by keyword rules. Apply provider/tenant usage policy and human
  escalation procedures as needed.
- HNSW, batch sizes, pool values, and model inference are configurable but have
  not been tuned using representative production load. Use the metrics before
  scaling.
- The local Compose database uses a named Docker volume and must not be treated
  as a backup strategy. Configure managed encrypted storage, backups, restore
  drills, TLS, alerting, and secret rotation before exposing the service.

**Status:** deployment assets and baseline guardrails are provided, but CourseLens
must not be described as production-ready until the external OIDC, real
PostgreSQL/Qwen/OpenAI end-to-end, isolation, performance, backup/restore, and
representative RAG evaluation gates above have passed.
