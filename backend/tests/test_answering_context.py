import json
from uuid import uuid4

import pytest

from app.answering.context import ContextBuilder
from app.answering.errors import ContextBudgetError
from app.answering.models import ConversationMessage
from app.retrieval.schemas import RetrievedChunk


class WordTokenCounter:
    @staticmethod
    def count_tokens(text: str) -> int:
        return len(text.split())


def make_chunk(
    content: str,
    *,
    start_ms: int = 0,
    end_ms: int = 5_000,
    lesson_id=None,
    distance: float = 0.1,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid4(),
        course_id=uuid4(),
        course_title="Course: Foundations",
        section_id=uuid4(),
        section_title="Section 1",
        lesson_id=lesson_id or uuid4(),
        lesson_title="Lesson: Embeddings",
        content=content,
        start_ms=start_ms,
        end_ms=end_ms,
        token_count=len(content.split()),
        source_cue_sequences=[4, 5],
        chunk_metadata={
            "source_format": "vtt",
            "source_cues": [{"sequence": 4, "identifier": "cue-a"}],
        },
        distance=distance,
        similarity=1.0 - distance,
    )


def test_context_formats_source_ids_metadata_and_timestamps_as_json():
    chunk = make_chunk("Vector search compares embedded text.")
    context = ContextBuilder(WordTokenCounter()).build(
        query="How does vector search work?",
        chunks=[chunk],
        token_budget=500,
    )

    payload = json.loads(context.user_message)
    source = payload["retrieved_sources"][0]
    assert source["source_chunk_id"] == str(chunk.chunk_id)
    assert source["course"]["title"] == chunk.course_title
    assert source["section"]["title"] == chunk.section_title
    assert source["lesson"]["title"] == chunk.lesson_title
    assert source["timestamp_ms"] == {"start": 0, "end": 5_000}
    assert source["chunk_metadata"] == chunk.chunk_metadata
    assert source["transcript_text"] == chunk.content
    assert context.token_count <= 500


def test_context_selects_ranked_whole_sources_without_truncating():
    best = make_chunk("Best evidence has complete source metadata.", distance=0.1)
    lower_ranked = make_chunk(
        "Another complete source should not fit in the remaining input budget.",
        distance=0.2,
    )
    builder = ContextBuilder(WordTokenCounter())
    one_source = builder.build(
        "Explain the evidence",
        [best],
        token_budget=500,
    )
    constrained = builder.build(
        "Explain the evidence",
        [lower_ranked, best],
        token_budget=one_source.token_count,
    )

    assert [source.chunk_id for source in constrained.sources] == [best.chunk_id]
    payload = json.loads(constrained.user_message)
    assert payload["retrieved_sources"][0]["transcript_text"] == best.content


def test_context_preserves_fused_or_reranked_result_order():
    dense_preferred = make_chunk("Dense ranking prefers this source.")
    fusion_preferred = make_chunk("Hybrid ranking prefers this source.")
    rerank_preferred = make_chunk("Cross-encoder ranking prefers this source.")
    fusion_preferred = fusion_preferred.model_copy(update={"fusion_score": 0.08})
    dense_preferred = dense_preferred.model_copy(update={"fusion_score": 0.02})
    rerank_preferred = rerank_preferred.model_copy(
        update={"fusion_score": 0.01, "reranker_score": 4.2}
    )

    context = ContextBuilder(WordTokenCounter()).build(
        "Which source ranks first?",
        [dense_preferred, rerank_preferred, fusion_preferred],
        token_budget=500,
    )

    assert [source.chunk_id for source in context.sources] == [
        rerank_preferred.chunk_id,
        fusion_preferred.chunk_id,
        dense_preferred.chunk_id,
    ]


def test_context_deduplicates_overlapping_text_only_for_same_lesson():
    lesson_id = uuid4()
    first = make_chunk(
        "The vector database stores normalized embedding vectors.",
        start_ms=0,
        end_ms=5_000,
        lesson_id=lesson_id,
        distance=0.1,
    )
    overlapping = make_chunk(
        "normalized embedding vectors for semantic similarity search.",
        start_ms=3_000,
        end_ms=7_000,
        lesson_id=lesson_id,
        distance=0.2,
    )
    other_lesson = make_chunk(
        overlapping.content,
        start_ms=3_000,
        end_ms=7_000,
        distance=0.3,
    )
    context = ContextBuilder(WordTokenCounter()).build(
        "How are vectors searched?",
        [first, overlapping, other_lesson],
        token_budget=1_000,
    )

    records = json.loads(context.user_message)["retrieved_sources"]
    assert records[0]["transcript_text"] == first.content
    assert records[1]["transcript_text"] == "for semantic similarity search."
    assert records[2]["transcript_text"] == other_lesson.content


def test_history_budget_keeps_recent_messages_and_drops_old_turns():
    history = [
        ConversationMessage(role="user", content="older " * 20),
        ConversationMessage(role="assistant", content="old answer " * 20),
        ConversationMessage(role="user", content="And how does that compare?"),
    ]
    context = ContextBuilder(WordTokenCounter()).build(
        "What about cosine distance?",
        [],
        token_budget=500,
        conversation_history=history,
        history_token_budget=12,
    )

    assert [message.content for message in context.conversation_history] == [
        "And how does that compare?"
    ]


def test_context_rejects_query_that_cannot_fit_available_budget():
    with pytest.raises(ContextBudgetError):
        ContextBuilder(WordTokenCounter()).build(
            "query " * 100,
            [],
            token_budget=10,
        )


def test_context_never_truncates_to_fit_a_source():
    chunk = make_chunk("important " * 100)
    context = ContextBuilder(WordTokenCounter()).build(
        "A short question",
        [chunk],
        token_budget=20,
    )

    assert context.sources == []
    assert json.loads(context.user_message)["retrieved_sources"] == []
