import asyncio
from types import SimpleNamespace
from uuid import uuid4

from app.answering.config import AnswerGenerationConfig
from app.answering.models import AnswerDraft, GroundedAnswer
from app.answering.service import RAGAnswerService
from app.retrieval.advanced import (
    AdvancedRetrievalConfig,
    AdvancedRetrievalService,
)
from app.retrieval.errors import RetrievalScopeError
from app.retrieval.hybrid import HybridRetrievalConfig
from app.retrieval.query import TransformedQuery
from app.retrieval.schemas import RetrievedChunk


def make_chunk(similarity: float, course_id=None) -> RetrievedChunk:
    content = "Retrieved evidence for a course question."
    return RetrievedChunk(
        chunk_id=uuid4(),
        course_id=course_id or uuid4(),
        course_title="Course",
        section_id=uuid4(),
        section_title="Section",
        lesson_id=uuid4(),
        lesson_title="Lesson",
        content=content,
        start_ms=1_000,
        end_ms=2_000,
        token_count=len(content.split()),
        source_cue_sequences=[1],
        chunk_metadata={},
        distance=1.0 - similarity,
        similarity=similarity,
    )


class FakeHybridService:
    config = HybridRetrievalConfig()

    def __init__(self, results_by_query):
        self.results_by_query = results_by_query
        self.queries = []

    async def search_hybrid(self, session, course_id, query, **kwargs):
        self.queries.append(query)
        return self.results_by_query.get(query, [])


class CorrectingTransformer:
    async def transform(self, query, history=()):
        return TransformedQuery(
            original_query=query,
            normalized_query=query,
            search_queries=["initial query"],
            transformed=False,
            reason="normalization_only",
        )

    async def rewrite_for_retrieval(self, query, history=()):
        return TransformedQuery(
            original_query=query,
            normalized_query=query,
            search_queries=["corrected query"],
            transformed=True,
            reason="retrieval_correction",
        )


class EmptyTransformer:
    async def transform(self, query, history=()):
        return TransformedQuery(
            original_query=query,
            normalized_query=query,
            search_queries=[query],
            transformed=False,
            reason="normalization_only",
        )

    async def rewrite_for_retrieval(self, query, history=()):
        return await self.transform(query, history)


class FakeProvider:
    def __init__(self):
        self.requests = []

    async def generate(self, request, response_model):
        self.requests.append((request, response_model))
        return AnswerDraft(
            answer="answer",
            source_chunk_ids=[],
            sections=[],
            abstained=True,
        )

    async def aclose(self):
        return None


class WordCounter:
    @staticmethod
    def count_tokens(text):
        return len(text.split())


class FakeTraceSink:
    def __init__(self):
        self.records = []

    async def emit(self, record):
        self.records.append(record)


def test_corrective_retrieval_rewrites_once_and_recovers_evidence():
    course_id = uuid4()
    weak, strong = make_chunk(0.2, course_id), make_chunk(0.9, course_id)
    hybrid = FakeHybridService({"initial query": [weak], "corrected query": [strong]})
    service = AdvancedRetrievalService(
        hybrid,
        config=AdvancedRetrievalConfig(
            minimum_evidence_similarity=0.8,
            max_correction_attempts=1,
        ),
        query_transformer=CorrectingTransformer(),
    )

    result = asyncio.run(service.retrieve(object(), course_id, "Question?"))

    assert hybrid.queries == ["initial query", "corrected query"]
    assert result.evidence_sufficient is True
    assert result.correction_attempts == 1
    assert set(result.search_queries) == {"initial query", "corrected query"}
    assert strong.chunk_id in {chunk.chunk_id for chunk in result.chunks}


def test_correction_is_bounded_and_abstains_without_evidence():
    hybrid = FakeHybridService({})
    provider = FakeProvider()
    trace_sink = FakeTraceSink()
    retrieval = AdvancedRetrievalService(
        hybrid,
        config=AdvancedRetrievalConfig(max_correction_attempts=2),
        query_transformer=EmptyTransformer(),
        trace_sink=trace_sink,
    )
    answer_service = RAGAnswerService(
        provider,
        WordCounter(),
        AnswerGenerationConfig(),
    )

    result = asyncio.run(
        retrieval.answer(
            object(),
            uuid4(),
            "Question?",
            answer_service,
        )
    )

    assert hybrid.queries == ["Question?"]
    assert result.retrieval.evidence_sufficient is False
    assert result.answer.abstained is True
    assert provider.requests == []
    assert trace_sink.records[0].abstained is True
    assert trace_sink.records[0].original_query == "Question?"


def test_reranking_must_be_explicitly_configured():
    try:
        AdvancedRetrievalService(
            SimpleNamespace(config=HybridRetrievalConfig()),
            config=AdvancedRetrievalConfig(reranking_enabled=True),
        )
    except ValueError as exc:
        assert "reranker is required" in str(exc)
    else:
        raise AssertionError("Enabled reranking must require a reranker instance.")


def test_advanced_answer_abstains_on_low_relevance_after_one_retry():
    course_id = uuid4()
    weak = make_chunk(0.1, course_id)
    hybrid = FakeHybridService({"initial query": [weak], "corrected query": [weak]})
    provider = FakeProvider()
    service = AdvancedRetrievalService(
        hybrid,
        config=AdvancedRetrievalConfig(
            minimum_evidence_similarity=0.8,
            max_correction_attempts=1,
        ),
        query_transformer=CorrectingTransformer(),
    )
    answer_service = RAGAnswerService(
        provider,
        WordCounter(),
        AnswerGenerationConfig(),
    )

    answer: GroundedAnswer = asyncio.run(
        service.answer(object(), course_id, "Question?", answer_service)
    ).answer

    assert answer.abstained is True
    assert provider.requests == []
    assert hybrid.queries == ["initial query", "corrected query"]


def test_advanced_retrieval_rejects_chunks_outside_course_scope():
    hybrid = FakeHybridService({"question": [make_chunk(0.9)]})
    service = AdvancedRetrievalService(
        hybrid,
        config=AdvancedRetrievalConfig(max_correction_attempts=0),
        query_transformer=EmptyTransformer(),
    )

    try:
        asyncio.run(service.retrieve(object(), uuid4(), "question"))
    except RetrievalScopeError as exc:
        assert "outside the requested course" in str(exc)
    else:
        raise AssertionError("Out-of-scope evidence must not be returned.")
