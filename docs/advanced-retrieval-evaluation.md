# Advanced Retrieval and Evaluation

## Retrieval architecture

`TranscriptRetrievalService` remains the dense baseline: Qwen query embeddings
and pgvector cosine distance. `HybridRetrievalService` adds independent,
course- and optional lesson-scoped PostgreSQL full-text search, then merges
ranked lists with weighted Reciprocal Rank Fusion (RRF). RRF uses
`weight / (rrf_constant + rank)`; PostgreSQL `ts_rank_cd` is used only as a
lexical ordering score and is not described as BM25.

The lexical path uses English `plainto_tsquery` with a GIN index over
`to_tsvector('english', content)`. Exact identifier-like terms (for example
`Qwen3-Embedding-0.6B`, `C++`, and `BM25`) are additionally matched literally
with escaped `ILIKE` predicates, so punctuation and identifiers are not left
solely to English stemming. Search results keep dense similarity, lexical
score/rank, RRF score, reranker score, and the original source metadata.

`AdvancedRetrievalService` supports dense, lexical, and hybrid strategies.
Optional cross-encoder reranking operates on a bounded candidate pool. The
Sentence Transformers model is loaded lazily and cached by its reranker
instance. The default recommendation is
`cross-encoder/ms-marco-MiniLM-L6-v2` (22.7M parameters, English MS MARCO
passage-ranking model); Sentence Transformers' PyTorch backend supports MPS
and automatically falls back to CPU when needed. The runtime used for
development reports Python 3.14, Sentence Transformers 6.3, PyTorch 2.15, and
Apple MPS availability. The reranker is disabled by default.

Official references:

- [Cross-Encoder model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)
- [Sentence Transformers Cross-Encoder usage and device selection](https://www.sbert.net/docs/cross_encoder/usage/efficiency.html)

## Query transformation and corrective retrieval

Queries are Unicode-normalized and whitespace-collapsed locally. The LLM
transformer is called only for detected follow-ups with conversation history,
explicit multi-part questions, or a bounded corrective retry after configured
relevance checks fail. Simple factual queries do not incur a transformation
call. Multi-part decomposition is limited to three search queries.

Correction attempts are capped (`RETRIEVAL_MAX_CORRECTION_ATTEMPTS`, default
one) and duplicate rewritten queries are not retried. Set
`RETRIEVAL_MINIMUM_EVIDENCE_SIMILARITY` and/or
`RETRIEVAL_MINIMUM_RERANKER_SCORE` only after evaluating them on course-specific
labels. If a configured threshold is not met after retries,
`AdvancedRetrievalService.answer()` passes no evidence to answer generation,
which returns an abstention without an LLM call. With no threshold configured,
non-empty retrieval is treated as evidence; deployments should calibrate a
threshold for reliable absent-course abstention.

## Configuration

The main settings are available in `.env.example`:

- `RETRIEVAL_STRATEGY`: `dense`, `lexical`, or `hybrid` (default).
- `RETRIEVAL_TOP_K`, `RETRIEVAL_CANDIDATE_POOL_SIZE`.
- `RETRIEVAL_RRF_CONSTANT`, `RETRIEVAL_DENSE_WEIGHT`,
  `RETRIEVAL_LEXICAL_WEIGHT`.
- `RETRIEVAL_RERANKING_ENABLED`, `RETRIEVAL_RERANKER_MODEL`,
  `RETRIEVAL_RERANKER_DEVICE`, and `RETRIEVAL_RERANKER_BATCH_SIZE`.
- `RETRIEVAL_QUERY_TRANSFORMATION_ENABLED` and
  `RETRIEVAL_QUERY_DECOMPOSITION_ENABLED`.
- `RETRIEVAL_QUERY_HISTORY_CHARACTER_LIMIT` bounds the recent conversation
  supplied to a rewrite. Query transformation is disabled by default; enabling
  it requires injecting an `LLMProvider`.
- `RETRIEVAL_MAX_CORRECTION_ATTEMPTS` and the optional relevance thresholds.

The full-text index is introduced by an additive Alembic migration. Apply
migrations normally before enabling lexical search; the initial migration is
unchanged.

## Evaluation

`backend/evaluation/data/retrieval_dataset.jsonl` contains hand-authored
question labels tied to stable chunk UUIDs in `corpus.jsonl`. It covers direct
facts, concepts, technical terms, a cross-lesson question, ambiguous and
follow-up queries, and a question absent from the course. This is a tiny,
synthetic two-lesson smoke corpus, not representative course content or an
expert-validated production gold set.

Run the repeatable PostgreSQL/Qwen benchmark from `backend/`:

```bash
uv run --frozen --group dev python -m evaluation.run_retrieval \
  --output evaluation/reports/retrieval.json
```

Set `COURSELENS_TEST_DATABASE_URL` to a separate, migrated PostgreSQL 17 /
pgvector 0.8.7 test database. Seed rows and embeddings are created inside a
transaction that is rolled back. The script compares dense, lexical, and
hybrid by default. `--with-reranker` downloads/runs the cross-encoder;
`--with-query-rewriting` makes opt-in provider calls and requires
`OPENAI_API_KEY`. These options are explicit to avoid unexpected downloads or
paid API requests. The report includes Recall@K, Precision@K, MRR, NDCG@K,
retrieval/reranking latency, and fixture abstention accuracy.

Answer-level citation precision, faithfulness, answer relevance, and
abstention quality are aggregated by `evaluation.metrics` from
`ManualAnswerJudgment` records. These scores must be entered and reviewed by
people; the code does not manufacture answer-quality labels. RAGAS is not used
for this retrieval-only smoke report: without a representative answer set and
reviewed reference judgments it would add model-judge variance rather than
validated evidence. No retrieval improvement is claimed until the full
variants are run on a representative, manually verified course dataset.

An answer judgment JSONL row has the shape
`{"example_id":"...","cited_chunk_ids":["..."],"abstained":false,"faithfulness":0.9,"answer_relevance":1.0,"abstention_correct":true}`.

## Trace privacy

`TraceSink` is replaceable; the included JSONL sink is local and opt-in.
Enable it with `RAG_TRACE_ENABLED=true`. It records query/chunk ranks and
scores, transformation/retrieval/reranking/generation latencies, token usage,
and abstention decisions. Query and transcript context are omitted by default;
set `RAG_TRACE_INCLUDE_CONTENT=true` only after reviewing data-handling
requirements. Trace files are written with owner-only permissions and the
default path is ignored by Git. API keys and provider request headers are never
included.
