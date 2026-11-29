# CourseLens

An AI-powered course assistant that helps students
understand and navigate course content through
natural-language questions.

## Core Features

- SRT and VTT transcript ingestion
- Timestamp-aware transcript chunking
- Semantic and hybrid search
- Retrieval-Augmented Generation (RAG)
- Source-grounded answers
- Lesson references with timestamps
- Conversational question answering

## Tech Stack

- Python
- FastAPI
- Next.js
- PostgreSQL
- pgvector

## Embedding and Vector Pipeline

- `Qwen/Qwen3-Embedding-0.6B` is loaded on first use and produces normalized
  1024-dimensional document and query vectors. Device selection prefers CUDA,
  then Apple Silicon MPS, and otherwise CPU; the device can be configured.
- The embedding service exposes Qwen's own tokenizer to the transcript chunker.
  Chunk token counts, timestamps, subtitle cue sequences, and VTT cue
  identifiers/settings are preserved with each chunk.
- `LessonIngestionService` processes one lesson per call, embeds chunks in
  configurable batches, and replaces that lesson's vectors within one
  transaction. Repository methods flush but never commit.
- `TranscriptChunkRepository` stores vectors using SQLAlchemy's pgvector
  `VECTOR(1024)` type. The original course-scoped cosine retrieval remains the
  dense baseline. Advanced retrieval can add English PostgreSQL full-text
  search, weighted reciprocal-rank fusion, and optional cross-encoder
  reranking; every strategy requires a course ID and supports optional lesson
  filtering.
- The initial Alembic migration enables pgvector and creates an HNSW index
  using `vector_cosine_ops`. A later additive migration adds the transcript
  full-text GIN index.

### Pipeline Validation

Run backend tests and linting from `backend/`:

```bash
uv run --frozen --group dev pytest
uv run --frozen --group dev ruff check app tests
```

Real database integration tests use a PostgreSQL 17 database with pgvector
0.8.7. Set `COURSELENS_TEST_DATABASE_URL` to an already migrated test database
to run them; all test rows are created in a transaction that is rolled back.
Set `COURSELENS_RUN_QWEN_SMOKE=1` to run actual Qwen inference and tokenizer
checks (the model may need to be downloaded first).

## RAG Answer Generation

- `RAGAnswerService` accepts the existing retrieval service's `RetrievedChunk`
  results, bounded conversation history, and a student query.
- Retrieved chunks are selected as complete sources under a configurable token
  budget. Transcript text is serialized separately from system instructions
  and treated as untrusted data.
- The initial provider is OpenAI Responses with configurable `LLM_MODEL`
  (default `gpt-6-luna`). Set `OPENAI_API_KEY` in `.env` or the deployment
  secret store; never commit a real key.
- The provider returns a strict Pydantic response containing answer text,
  source chunk IDs, optional sections, and an abstention flag. The backend
  rejects unknown citations and resolves lesson metadata and millisecond
  timestamps from the retrieved database results.
- If no acceptable chunks fit the prompt, generation is skipped and a standard
  abstention is returned.

See [RAG generation architecture](./docs/rag-generation-architecture.md) and
[answer prompt policy](./docs/prompts/course-assistant.md). The optional real
OpenAI provider test runs only when `OPENAI_API_KEY` is configured and
`COURSELENS_RUN_LLM_INTEGRATION=1`.

## Advanced Retrieval and Evaluation

- `AdvancedRetrievalService` supports dense, lexical, and hybrid search,
  optional query transformation, cached cross-encoder reranking, and bounded
  corrective retries. Simple factual queries do not trigger extra LLM calls.
- The small two-lesson evaluation corpus is synthetic and only smoke-tests the
  benchmark workflow. It is not representative evidence of retrieval quality.
  Supply a separate migrated database via `COURSELENS_TEST_DATABASE_URL` and
  run `uv run --frozen --group dev python -m evaluation.run_retrieval --output evaluation/reports/result.json`
  from `backend/` to measure the default dense, lexical, and hybrid variants.
  Reranking and provider-backed rewriting require explicit flags.
- Optional JSONL traces are disabled by default; query and transcript content
  remain redacted unless `RAG_TRACE_INCLUDE_CONTENT=true` is explicitly set.

See [advanced retrieval and evaluation](./docs/advanced-retrieval-evaluation.md)
for configuration, benchmark limitations, manual answer-judgment metrics, and
trace privacy details.

## Backend API

The FastAPI backend exposes versioned, owner-scoped course management, subtitle
upload/ingestion jobs, and grounded course chat under `/api/v1`. Configure
`API_BEARER_TOKEN` and `API_OWNER_ID`; protected API requests fail closed if
either is absent. The current authentication principal is single-owner and is
not a multi-user identity provider. See [backend API documentation](./docs/backend-api.md)
for endpoints, upload limits, job retry behavior, migration/backfill guidance,
and SSE event format.

## Frontend

The Next.js app lives in [`frontend/`](./frontend/README.md). It provides a
course library, section and lesson organization, subtitle upload/indexing
progress, and course-scoped chat with verified source cards.

The frontend server proxies requests to FastAPI and injects `API_BEARER_TOKEN`
server-side. Copy the token from the repository-root `.env` into
`frontend/.env.local`; never expose it with a `NEXT_PUBLIC_` variable. See the
[frontend setup guide](./frontend/README.md) for development and test commands.
The current frontend is private/single-owner only; require real user
authentication or a trusted access gateway before exposing it publicly.
