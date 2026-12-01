# CourseLens

<div align="center">

<img src="./frontend/public/courselens-logo.svg" alt="CourseLens" width="286" />

**Turn course transcripts into a course-aware, source-grounded AI assistant.**

[![CI](https://github.com/codzenn/CourseLens/actions/workflows/ci.yml/badge.svg)](https://github.com/codzenn/CourseLens/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=next.js&logoColor=white)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![pgvector](https://img.shields.io/badge/pgvector-0.8.7-2F855A)](https://github.com/pgvector/pgvector)

Upload SRT or VTT lessons, index timestamped transcript chunks, and ask natural-language questions that return answers with verified lesson and timestamp citations.

</div>

---

## Table of Contents

- [Why CourseLens](#why-courselens)
- [Core Features](#core-features)
- [How It Works](#how-it-works)
- [Architecture](#architecture)
- [Technology](#technology)
- [Repository Layout](#repository-layout)
- [Quick Start](#quick-start)
- [Local Development](#local-development)
- [Configuration](#configuration)
- [Docker Deployment](#docker-deployment)
- [API](#api)
- [Testing](#testing)
- [Evaluation](#evaluation)
- [Observability and Operations](#observability-and-operations)
- [Security and Privacy](#security-and-privacy)
- [Known Production Gates](#known-production-gates)
- [Documentation](#documentation)

---

## Why CourseLens

CourseLens is a complete course RAG system rather than a thin chat wrapper. It connects subtitle ingestion, vector and lexical retrieval, answer generation, citation validation, durable background jobs, authentication, and a modern workspace in one deployable application.

The system is designed around four guarantees:

1. **Course boundaries are enforced.** Retrieval and chat remain scoped to an authenticated owner's course.
2. **Answers must be grounded.** Generated source IDs are checked against the retrieved evidence before an answer is released.
3. **Citation metadata is authoritative.** Lesson names, transcript excerpts, cue identifiers, and millisecond timestamps come from PostgreSQL, not model-generated text.
4. **Ingestion is durable.** PostgreSQL stores upload jobs and supports atomic claiming across multiple worker replicas.

## Core Features

### Course workspace

- Branded CourseLens workspace with installable PWA metadata
- Course, section, and lesson organization
- Auth.js OIDC sign-in with protected workspace routes
- Upload progress and ingestion job status
- Course-scoped chat conversations
- Verified source cards with lesson and timestamp metadata
- Server-Sent Event answer streaming
- Responsive, accessible light and dark UI

### Transcript ingestion

- UTF-8 SRT and VTT parsing
- Cue normalization and timestamp preservation
- Token-aware chunking
- Submission size, extension, manifest, and batch validation
- Per-course SHA-256 upload deduplication
- Atomic lesson-vector replacement
- Retryable database-backed ingestion jobs

### Retrieval

- Dense pgvector cosine search
- PostgreSQL English full-text search
- Weighted Reciprocal Rank Fusion for hybrid retrieval
- Optional cross-encoder reranking
- Optional query transformation and bounded corrective retries
- Optional lesson filtering
- Configurable candidate pool and result count

### Grounded answer generation

- OpenAI Responses structured output
- Pydantic-constrained answer schemas
- Transcript text isolated as untrusted source data
- Conversation history and source context budgets
- Citation ID validation
- Standard abstention when evidence is insufficient
- Course, section, lesson, cue, and timestamp resolution

### Platform guardrails

- OIDC access-token verification and user ownership mapping
- PostgreSQL-backed fixed-window rate limiting
- Generic API error envelopes
- Sanitized upload and ingestion errors
- Readiness, liveness, and Prometheus metrics endpoints
- Private production Docker network
- Non-root backend and frontend containers
- Explicit migrations and persistent model/database volumes

## How It Works

```mermaid
flowchart LR
    U[Student] --> W[Next.js workspace]
    W -->|OIDC session| P[Same-origin auth proxy]
    P -->|Bearer access token| A[FastAPI API]

    A -->|Validate and queue| J[(PostgreSQL jobs)]
    J -->|Atomic claims| X[Ingestion worker]
    X -->|Parse, chunk, embed| Q[Qwen3 embedding model]
    X -->|Store vectors and metadata| D[(PostgreSQL + pgvector)]

    U -->|Ask question| W
    W -->|Course and lesson context| A
    A -->|Dense, lexical, or hybrid retrieval| D
    D -->|Ranked transcript chunks| R[Retrieval pipeline]
    R -->|Optional reranking| C[Cross-encoder]
    R -->|Verified evidence| G[RAG answer provider]
    G -->|Structured answer| V[Citation validator]
    V -->|Answer plus database sources| W
```

### Ingestion pipeline

1. The API validates each UTF-8 SRT or VTT file and matches it to a lesson manifest.
2. Subtitle content is SHA-256 deduplicated within the course.
3. A lesson and durable ingestion job are persisted.
4. A worker claims queued jobs atomically.
5. The parser preserves cue text and timing.
6. The transcript is split with the Qwen tokenizer into timestamp-aware chunks.
7. Chunk embeddings replace the lesson's existing vectors in one transaction.

### Retrieval and answer pipeline

1. The user query is embedded by Qwen3-Embedding-0.6B.
2. Dense pgvector search, PostgreSQL full-text search, or hybrid RRF is executed.
3. Optional reranking or query correction narrows or improves candidates.
4. Whole transcript chunks fitting the configured token budget are selected.
5. The structured LLM response is parsed.
6. Every source chunk ID is validated against the exact retrieved context.
7. Lesson, section, cue, excerpt, and millisecond timestamp metadata are resolved from PostgreSQL.
8. Final answers and verified citations are persisted and returned.

## Architecture

| Component | Responsibility |
| --- | --- |
| `frontend/` | Next.js 16 App Router UI, Auth.js OIDC, server-side API proxy, course workspace |
| `backend/app/api/` | Versioned REST API, authentication dependencies, upload and chat application services |
| `backend/app/ingestion/` | SRT/VTT parsers, timestamp-aware chunker, lesson ingestion |
| `backend/app/embeddings/` | Qwen embedding and tokenizer integration |
| `backend/app/retrieval/` | Dense, lexical, hybrid, reranking, and query transformation |
| `backend/app/answering/` | Context budgeting, prompts, structured generation, source validation |
| `backend/app/models/` | SQLAlchemy entities for users, courses, lessons, jobs, conversations, and messages |
| `backend/app/repositories/` | Transcript and vector persistence |
| `backend/alembic/` | Schema migrations |
| `backend/evaluation/` | Synthetic retrieval benchmark and answer judgment metrics |

## Technology

### Backend

- Python 3.14
- FastAPI and Pydantic
- SQLAlchemy async + asyncpg
- Alembic
- PostgreSQL 17
- pgvector 0.8.7
- Sentence Transformers / PyTorch
- Qwen3-Embedding-0.6B
- OpenAI Responses API
- Prometheus client
- Uvicorn

### Frontend

- Next.js 16 App Router
- React 19
- TypeScript
- Tailwind CSS 4
- Auth.js / next-auth
- Radix UI
- Vitest and Testing Library
- Playwright

### Delivery

- Docker multi-stage builds
- Docker Compose
- GitHub Actions
- Non-root runtime users
- uv dependency and lockfile management

## Repository Layout

```text
.
├── backend/
│   ├── app/
│   │   ├── api/                 # FastAPI routes and application services
│   │   ├── answering/           # RAG prompts, context, provider, validation
│   │   ├── embeddings/          # Qwen embedding service
│   │   ├── ingestion/           # Subtitle parsing, chunking, job processing
│   │   ├── models/              # SQLAlchemy models
│   │   ├── repositories/        # Data access
│   │   └── retrieval/           # Dense, lexical, hybrid, reranking
│   ├── alembic/                 # Database migrations
│   ├── evaluation/              # Retrieval benchmark utilities
│   └── tests/
├── frontend/
│   ├── src/app/                 # Public and protected App Router routes
│   ├── src/components/          # Workspace UI and shared states
│   ├── src/lib/                 # API client and shared types
│   ├── public/                  # Brand assets, favicons, and web manifest
│   └── e2e/
├── docs/                        # Architecture, API, retrieval, and operations guides
├── .env.example
├── compose.yaml
└── compose.production.yaml
```

## Quick Start

CourseLens requires PostgreSQL, an OIDC provider, and an OpenAI API key for live answer generation.

### Prerequisites

- Python 3.14
- Node.js 24
- Docker and Docker Compose
- uv
- An OIDC tenant/client
- Optional for live answers: `OPENAI_API_KEY`

### 1. Start PostgreSQL

From the repository root:

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD and the OIDC settings in .env.

docker compose up -d db
```

The database listens only on `127.0.0.1:${POSTGRES_PORT}`. The default local port is `5433`.

### 2. Install and migrate the backend

```bash
cd backend
uv sync --frozen --group dev
uv run --frozen alembic upgrade head
```

Start the API:

```bash
uv run --frozen uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start a separate ingestion worker:

```bash
uv run --frozen python -m app.worker
```

API docs:

- [http://127.0.0.1:8000/api/v1/docs](http://127.0.0.1:8000/api/v1/docs)
- [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)
- [http://127.0.0.1:8000/health/ready](http://127.0.0.1:8000/health/ready)

### 3. Configure and start the frontend

```bash
cd frontend
cp .env.local.example .env.local
npm ci
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

Register this redirect URI with the OIDC provider:

```text
http://localhost:3000/api/auth/callback/courselens-oidc
```

Use the provider's configured audience parameter and API audience for access-token issuance.

## Local Development

Run services in separate terminals:

```bash
# Terminal 1: PostgreSQL
docker compose up db

# Terminal 2: API
cd backend
uv run --frozen uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 3: worker
cd backend
uv run --frozen python -m app.worker

# Terminal 4: web
cd frontend
npm run dev
```

Backend verification:

```bash
cd backend
uv run --frozen --group dev ruff check app tests evaluation
uv run --frozen --group dev pytest -q
uv run --frozen alembic check
```

Frontend verification:

```bash
cd frontend
npm run typecheck
npm run lint
npm test
npm run test:e2e
npm run build
```

## Configuration

### Root backend environment

Copy `.env.example` and provide at least:

| Variable | Purpose |
| --- | --- |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | PostgreSQL connection |
| `POSTGRES_HOST`, `POSTGRES_PORT` | Database network location |
| `OIDC_ISSUER`, `OIDC_AUDIENCE`, `OIDC_JWKS_URL` | API bearer-token validation |
| `OPENAI_API_KEY` | Live answer generation |
| `LLM_MODEL` | OpenAI Responses model |
| `RETRIEVAL_STRATEGY` | `dense`, `lexical`, or `hybrid` |

Default retrieval is hybrid. The Qwen embedder is loaded on first use and automatically prefers CUDA, Apple MPS, or CPU.

Important upload and API limits:

| Variable | Default |
| --- | --- |
| `API_MAX_UPLOAD_BYTES` | 5 MB per file |
| `API_MAX_UPLOAD_FILES` | 10 files |
| `API_MAX_UPLOAD_BATCH_BYTES` | 20 MB |
| `API_RATE_LIMIT_PER_MINUTE` | 600 |
| `API_CHAT_RATE_LIMIT_PER_MINUTE` | 30 |
| `API_UPLOAD_RATE_LIMIT_PER_MINUTE` | 10 |

For production secrets, `POSTGRES_PASSWORD_FILE` is supported and `compose.production.yaml` uses Docker Compose secrets.

### Frontend environment

Copy `frontend/.env.local.example` for local development or `frontend/.env.production.example` for deployment.

| Variable | Purpose |
| --- | --- |
| `AUTH_URL` | Canonical public frontend URL |
| `AUTH_SECRET` | Auth.js encrypted session secret |
| `OIDC_ISSUER` | Identity provider issuer |
| `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` | OIDC application credentials |
| `OIDC_AUDIENCE` | API access-token audience |
| `OIDC_AUDIENCE_PARAMETER` | Provider-specific audience authorization parameter |
| `COURSELENS_API_URL` | Server-side backend URL |
| `API_PROXY_MAX_BODY_BYTES` | Maximum request body accepted by the API proxy |

Generate an Auth.js secret:

```bash
openssl rand -base64 32
```

## Docker Deployment

CourseLens provides a production Compose stack containing PostgreSQL, migrations, API, worker, and web containers.

Prepare the environment:

```bash
cp .env.example .env
cp frontend/.env.production.example frontend/.env.production
```

Set strong database credentials, OIDC values, API key, `AUTH_URL`, `AUTH_SECRET`, and OIDC client credentials.

Build and deploy:

```bash
docker compose -f compose.production.yaml build
docker compose -f compose.production.yaml up -d db
docker compose -f compose.production.yaml --profile tools run --rm migrate
docker compose -f compose.production.yaml up -d api worker web
```

Migrations run as a separate deployment task. API replicas do not migrate the database at startup.

The web port is looped back to `127.0.0.1:${WEB_PORT:-3000}`. Place a TLS reverse proxy in front of it and keep PostgreSQL and the API on the private Compose network.

## API

The versioned API is served under `/api/v1`. OpenAPI is available at:

```text
/api/v1/docs
/api/v1/redoc
/api/v1/openapi.json
```

Successful responses use:

```json
{"data": {}}
```

Errors use:

```json
{
  "error": {
    "code": "example_error",
    "message": "Human-readable description",
    "details": []
  }
}
```

### Main endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/v1/courses` | Create a course |
| `GET` | `/api/v1/courses` | List owned courses |
| `GET` | `/api/v1/courses/{course_id}` | Get course details |
| `PATCH` | `/api/v1/courses/{course_id}` | Update a course |
| `DELETE` | `/api/v1/courses/{course_id}` | Delete a course |
| `POST` | `/api/v1/courses/{course_id}/sections` | Create a section |
| `POST` | `/api/v1/courses/{course_id}/lessons/uploads` | Upload SRT/VTT lessons |
| `GET` | `/api/v1/courses/{course_id}/ingestion-jobs/{job_id}` | Poll ingestion status |
| `POST` | `/api/v1/courses/{course_id}/ingestion-jobs/{job_id}/retry` | Retry ingestion |
| `POST` | `/api/v1/courses/{course_id}/chat` | Ask a course question |
| `POST` | `/api/v1/courses/{course_id}/chat/stream` | Stream status and verified citations |
| `GET` | `/api/v1/conversations/{conversation_id}` | Get conversation metadata |
| `GET` | `/api/v1/conversations/{conversation_id}/messages` | List conversation messages |

Every resource endpoint under `/api/v1` requires OIDC authentication and owner scoping. See [the backend API guide](./docs/backend-api.md) for the full route and payload contract.

## Testing

CourseLens separates deterministic unit tests, PostgreSQL integration tests, live-provider smoke tests, frontend browser tests, and Docker validation.

Backend:

```bash
cd backend
uv run --frozen --group dev pytest -q
uv run --frozen --group dev ruff check app tests evaluation
```

Optional database integration:

```bash
COURSELENS_TEST_DATABASE_URL=postgresql+asyncpg://user:password@127.0.0.1:5432/courselens_test \
uv run --frozen --group dev pytest -q
```

Use an isolated, migrated PostgreSQL 17/pgvector 0.8.7 database.

Optional live model checks:

```bash
COURSELENS_RUN_QWEN_SMOKE=1 uv run --frozen --group dev pytest tests/test_qwen_smoke.py -q
COURSELENS_RUN_LLM_INTEGRATION=1 uv run --frozen --group dev pytest tests/test_openai_provider_integration.py -q
```

These require model downloads or paid provider credentials and are disabled by default.

Frontend:

```bash
cd frontend
npm test
npm run test:e2e
npm run typecheck
npm run lint
npm run build
```

GitHub Actions validates backend lint/tests/migrations, frontend unit/E2E/type/build checks, and both Docker builds.

## Evaluation

The included retrieval corpus is synthetic and intentionally small: a smoke benchmark across two lessons, not representative evidence of production retrieval quality.

Run dense, lexical, and hybrid variants against an isolated migrated database:

```bash
cd backend
COURSELENS_TEST_DATABASE_URL=postgresql+asyncpg://user:password@127.0.0.1:5432/courselens_test \
uv run --frozen --group dev python -m evaluation.run_retrieval \
  --output evaluation/reports/retrieval.json
```

For optional reranking or provider-backed query rewriting:

```bash
uv run --frozen --group dev python -m evaluation.run_retrieval \
  --output evaluation/reports/retrieval.json \
  --with-reranker \
  --with-query-rewriting
```

The benchmark reports Recall, Precision, MRR, NDCG, latency, and abstention accuracy. It does not replace a representative, manually adjudicated course-quality evaluation.

See [advanced retrieval and evaluation](./docs/advanced-retrieval-evaluation.md).

## Observability and Operations

| Surface | URL or behavior |
| --- | --- |
| Liveness | `GET /health/live` |
| Full health | `GET /health` |
| Readiness | `GET /health/ready` |
| Metrics | `GET /internal/metrics` |
| Ingestion jobs | PostgreSQL-owned durable queue |
| RAG traces | Optional local JSONL sink |

The metrics endpoint uses a private Prometheus registry and should not be publicly exposed.

RAG tracing is disabled by default:

```dotenv
RAG_TRACE_ENABLED=false
RAG_TRACE_PATH=var/rag-traces.jsonl
RAG_TRACE_INCLUDE_CONTENT=false
```

Query and transcript content remain redacted unless content capture is explicitly enabled. Trace files are owner-only and provider secrets/request headers are excluded.

## Security and Privacy

- OIDC bearer access tokens are cryptographically verified against issuer, audience, subject, expiration, JWKS, and allowed asymmetric algorithms.
- Verified `(issuer, subject)` claims map to a local user record; client-supplied owner IDs are ignored.
- Course, section, lesson, upload job, conversation, and message queries are owner-scoped.
- Cross-owner resources fail closed as not found.
- PostgreSQL-backed rate limits operate across API replicas.
- Uploads are restricted by extension, UTF-8 validity, parser success, file count, and byte limits.
- Filenames are metadata only and never become filesystem paths.
- SQL is parameterized through SQLAlchemy.
- The API access token remains in an encrypted, HttpOnly server-side Auth.js session.
- Production Compose keeps API/PostgreSQL private and the web listener loopback-bound.

See [production readiness](./docs/production-readiness.md) before any deployment.

## Known Production Gates

CourseLens includes substantial deployment guardrails, but the repository itself should not be represented as fully production-ready until these checks are complete:

- Provision and live-test a real OIDC tenant, client, redirect URI, JWKS, audience, and access-token lifetime.
- Run the complete upload-to-citation workflow with real Qwen and OpenAI services.
- Complete multi-user isolation testing across all course resources.
- Establish representative retrieval and answer-evaluation datasets with manual adjudication.
- Tune vector indexes, pool sizes, worker replicas, and model cache capacity for real load.
- Configure TLS, secret rotation, encrypted backups, restore drills, monitoring, and alerting.
- Implement access-token refresh if users need sessions beyond provider token lifetime.
- Review provider terms and data residency for private course transcripts.

The included status, CI, test, and benchmark results should be read as engineering evidence, not as a guarantee of production suitability. Do not expose private course material until the gates above are addressed.

## Documentation

- [Backend API guide](./docs/backend-api.md)
- [RAG generation architecture](./docs/rag-generation-architecture.md)
- [Advanced retrieval and evaluation](./docs/advanced-retrieval-evaluation.md)
- [Production readiness guide](./docs/production-readiness.md)
- [Course assistant prompt policy](./docs/prompts/course-assistant.md)
