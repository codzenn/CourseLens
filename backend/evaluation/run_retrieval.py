import argparse
import asyncio
import json
import os
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.answering.provider import LLMProvider
from app.embeddings.service import QwenEmbeddingService
from app.models import Course, Lesson, Section, TranscriptChunk
from app.retrieval.advanced import (
    AdvancedRetrievalConfig,
    AdvancedRetrievalService,
)
from app.retrieval.config import RetrievalConfig
from app.retrieval.hybrid import HybridRetrievalConfig, HybridRetrievalService
from app.retrieval.query import QueryTransformer
from app.retrieval.reranker import (
    CrossEncoderRerankerConfig,
    SentenceTransformersCrossEncoderReranker,
)
from app.retrieval.service import TranscriptRetrievalService
from evaluation.metrics import abstention_accuracy, retrieval_metrics
from evaluation.schemas import (
    EvaluationChunk,
    EvaluationExample,
    validate_evaluation_set,
)

DATA_DIR = Path(__file__).parent / "data"


def _read_jsonl(path: Path, model):
    with path.open(encoding="utf-8") as source:
        return [
            model.model_validate(json.loads(line)) for line in source if line.strip()
        ]


async def _seed_corpus(
    session: AsyncSession,
    corpus: list[EvaluationChunk],
    embeddings_service: QwenEmbeddingService,
) -> tuple[UUID, dict[str, UUID]]:
    course_id = uuid4()
    section_ids = {chunk.lesson_key: uuid4() for chunk in corpus}
    lesson_ids = {chunk.lesson_key: uuid4() for chunk in corpus}
    course = Course(id=course_id, title="CourseLens Retrieval Evaluation Fixture")
    sections = [
        Section(
            id=section_ids[lesson_key],
            course_id=course_id,
            title=next(
                chunk.section_title
                for chunk in corpus
                if chunk.lesson_key == lesson_key
            ),
            position=index,
        )
        for index, lesson_key in enumerate(section_ids)
    ]
    lessons = [
        Lesson(
            id=lesson_ids[lesson_key],
            section_id=section_ids[lesson_key],
            title=next(
                chunk.lesson_title for chunk in corpus if chunk.lesson_key == lesson_key
            ),
            position=0,
            original_filename=f"{lesson_key}.vtt",
            source_format="vtt",
        )
        for lesson_key in section_ids
    ]
    vectors = embeddings_service.embed_documents([chunk.content for chunk in corpus])
    chunk_indices = _chunk_indices(corpus)
    stored_chunks = [
        TranscriptChunk(
            id=chunk.chunk_id,
            lesson_id=lesson_ids[chunk.lesson_key],
            chunk_index=chunk_indices[chunk.chunk_id],
            content=chunk.content,
            start_ms=chunk.start_ms,
            end_ms=chunk.end_ms,
            token_count=max(1, len(chunk.content.split())),
            source_cue_sequences=chunk.source_cue_sequences,
            chunk_metadata={"evaluation_chunk_id": str(chunk.chunk_id)},
            embedding=vector.tolist(),
        )
        for chunk, vector in zip(corpus, vectors, strict=True)
    ]
    session.add_all([course, *sections, *lessons, *stored_chunks])
    await session.flush()
    return course_id, lesson_ids


def _chunk_indices(corpus: list[EvaluationChunk]) -> dict[UUID, int]:
    next_index: dict[str, int] = {}
    chunk_indices: dict[UUID, int] = {}
    for chunk in corpus:
        chunk_indices[chunk.chunk_id] = next_index.get(chunk.lesson_key, 0)
        next_index[chunk.lesson_key] = chunk_indices[chunk.chunk_id] + 1
    return chunk_indices


async def _run(
    *,
    database_url: str,
    corpus: list[EvaluationChunk],
    examples: list[EvaluationExample],
    include_reranker: bool,
    include_query_rewriting: bool,
    minimum_evidence_similarity: float | None,
    top_k: int,
) -> dict:
    engine = create_async_engine(database_url, pool_pre_ping=True)
    embedding_service = QwenEmbeddingService()
    query_provider: LLMProvider | None = None

    try:
        if include_query_rewriting:
            from app.answering.providers.openai import create_openai_provider
            from app.core.config import settings

            query_provider = create_openai_provider(settings)
        async with engine.connect() as connection:
            outer_transaction = await connection.begin()
            session = AsyncSession(
                bind=connection,
                expire_on_commit=False,
                join_transaction_mode="create_savepoint",
            )
            try:
                version, pgvector_version = (
                    await session.execute(
                        text(
                            "SELECT current_setting('server_version_num')::int, "
                            "(SELECT extversion FROM pg_extension "
                            "WHERE extname = 'vector')"
                        )
                    )
                ).one()
                if version // 10000 != 17 or pgvector_version != "0.8.7":
                    raise RuntimeError(
                        "Evaluation requires PostgreSQL 17 and pgvector 0.8.7."
                    )
                course_id, _ = await _seed_corpus(
                    session,
                    corpus,
                    embedding_service,
                )
                dense_service = TranscriptRetrievalService(
                    embedding_service,
                    RetrievalConfig(top_k=top_k),
                )
                hybrid_service = HybridRetrievalService(
                    dense_service,
                    HybridRetrievalConfig(
                        top_k=top_k,
                        candidate_pool_size=max(top_k, 40),
                    ),
                )
                variants = {
                    "dense": AdvancedRetrievalService(
                        hybrid_service,
                        config=AdvancedRetrievalConfig(
                            strategy="dense",
                            top_k=top_k,
                            candidate_pool_size=max(top_k, 40),
                            minimum_evidence_similarity=minimum_evidence_similarity,
                        ),
                        query_transformer=QueryTransformer(enabled=False),
                    ),
                    "lexical": AdvancedRetrievalService(
                        hybrid_service,
                        config=AdvancedRetrievalConfig(
                            strategy="lexical",
                            top_k=top_k,
                            candidate_pool_size=max(top_k, 40),
                            minimum_evidence_similarity=minimum_evidence_similarity,
                        ),
                        query_transformer=QueryTransformer(enabled=False),
                    ),
                    "hybrid": AdvancedRetrievalService(
                        hybrid_service,
                        config=AdvancedRetrievalConfig(
                            strategy="hybrid",
                            top_k=top_k,
                            candidate_pool_size=max(top_k, 40),
                            minimum_evidence_similarity=minimum_evidence_similarity,
                        ),
                        query_transformer=QueryTransformer(enabled=False),
                    ),
                }
                if include_reranker:
                    variants["hybrid_with_reranking"] = AdvancedRetrievalService(
                        hybrid_service,
                        config=AdvancedRetrievalConfig(
                            strategy="hybrid",
                            top_k=top_k,
                            candidate_pool_size=max(top_k, 40),
                            reranking_enabled=True,
                            minimum_evidence_similarity=minimum_evidence_similarity,
                        ),
                        query_transformer=QueryTransformer(enabled=False),
                        reranker=SentenceTransformersCrossEncoderReranker(
                            CrossEncoderRerankerConfig()
                        ),
                    )
                if include_query_rewriting:
                    variants["hybrid_with_query_rewriting"] = AdvancedRetrievalService(
                        hybrid_service,
                        config=AdvancedRetrievalConfig(
                            strategy="hybrid",
                            top_k=top_k,
                            candidate_pool_size=max(top_k, 40),
                            minimum_evidence_similarity=minimum_evidence_similarity,
                        ),
                        query_transformer=QueryTransformer(
                            query_provider,
                            enabled=True,
                        ),
                    )

                report: dict[str, dict] = {}
                for name, service in variants.items():
                    ranked_ids: dict[str, list[UUID]] = {}
                    latencies: dict[str, float] = {}
                    reranking_latencies: dict[str, float] = {}
                    abstentions: dict[str, bool] = {}
                    per_query: dict[str, dict] = {}
                    for example in examples:
                        started = perf_counter()
                        result = await service.retrieve(
                            session,
                            course_id,
                            example.question,
                            conversation_history=example.conversation_history,
                        )
                        elapsed_ms = (perf_counter() - started) * 1_000
                        ranked_ids[example.example_id] = [
                            UUID(chunk.chunk_metadata["evaluation_chunk_id"])
                            for chunk in result.chunks
                        ]
                        latencies[example.example_id] = elapsed_ms
                        reranking_latencies[example.example_id] = (
                            result.reranking_latency_ms
                        )
                        abstentions[example.example_id] = not result.evidence_sufficient
                        per_query[example.example_id] = {
                            "ranked_chunk_ids": [
                                str(chunk_id)
                                for chunk_id in ranked_ids[example.example_id]
                            ],
                            "evidence_sufficient": result.evidence_sufficient,
                            "retrieval_latency_ms": elapsed_ms,
                            "query_transformation_latency_ms": (
                                result.query_transformation_latency_ms
                            ),
                            "reranking_latency_ms": result.reranking_latency_ms,
                            "correction_attempts": result.correction_attempts,
                            "search_queries": result.search_queries,
                        }
                    metrics = retrieval_metrics(
                        examples,
                        ranked_ids,
                        k=top_k,
                        latencies_ms=latencies,
                        reranking_latencies_ms=reranking_latencies,
                    )
                    metrics["abstention_accuracy"] = abstention_accuracy(
                        examples,
                        abstentions,
                    )
                    category_metrics = {}
                    for category in sorted({example.category for example in examples}):
                        category_examples = [
                            example
                            for example in examples
                            if example.category == category
                        ]
                        category_ids = {
                            example.example_id for example in category_examples
                        }
                        category_metrics[category] = retrieval_metrics(
                            category_examples,
                            ranked_ids,
                            k=top_k,
                            latencies_ms={
                                key: value
                                for key, value in latencies.items()
                                if key in category_ids
                            },
                            reranking_latencies_ms={
                                key: value
                                for key, value in reranking_latencies.items()
                                if key in category_ids
                            },
                        )
                    report[name] = {
                        "metrics": metrics,
                        "per_category": category_metrics,
                        "per_query": per_query,
                    }
                return {
                    "benchmark": "synthetic CourseLens smoke corpus",
                    "postgresql_major_version": version // 10000,
                    "pgvector_version": pgvector_version,
                    "embedding_model": embedding_service.config.model_name,
                    "top_k": top_k,
                    "minimum_evidence_similarity": minimum_evidence_similarity,
                    "variants": report,
                    "interpretation": (
                        "This small synthetic corpus validates the evaluation "
                        "workflow only; it is not evidence of production retrieval "
                        "quality or improvement."
                    ),
                }
            finally:
                await session.close()
                await outer_transaction.rollback()
    finally:
        if query_provider is not None:
            await query_provider.aclose()
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate CourseLens retrieval variants on the labeled fixture."
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Path for the JSON report.",
    )
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--minimum-evidence-similarity", type=float)
    parser.add_argument(
        "--with-reranker",
        action="store_true",
        help="Download and run the configured cross-encoder.",
    )
    parser.add_argument(
        "--with-query-rewriting",
        action="store_true",
        help="Make opt-in OpenAI calls for eligible query transformations.",
    )
    arguments = parser.parse_args()
    database_url = os.getenv("COURSELENS_TEST_DATABASE_URL")
    if not database_url:
        parser.error(
            "Set COURSELENS_TEST_DATABASE_URL to an isolated, migrated test database."
        )
    if not 1 <= arguments.top_k <= 100:
        parser.error("--top-k must be between 1 and 100.")
    if arguments.with_query_rewriting and not os.getenv("OPENAI_API_KEY"):
        parser.error("--with-query-rewriting requires OPENAI_API_KEY.")

    corpus = _read_jsonl(DATA_DIR / "corpus.jsonl", EvaluationChunk)
    examples = _read_jsonl(DATA_DIR / "retrieval_dataset.jsonl", EvaluationExample)
    try:
        validate_evaluation_set(corpus, examples)
    except ValueError as exc:
        parser.error(str(exc))

    report = asyncio.run(
        _run(
            database_url=database_url,
            corpus=corpus,
            examples=examples,
            include_reranker=arguments.with_reranker,
            include_query_rewriting=arguments.with_query_rewriting,
            minimum_evidence_similarity=arguments.minimum_evidence_similarity,
            top_k=arguments.top_k,
        )
    )
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote evaluation report to {arguments.output}")


if __name__ == "__main__":
    main()
