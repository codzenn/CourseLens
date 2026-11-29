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
  `VECTOR(1024)` type and retrieves them by ascending cosine distance. Every
  search requires a course ID; a lesson ID can further restrict the results.
- The initial Alembic migration enables pgvector and creates an HNSW index
  using `vector_cosine_ops`.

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
