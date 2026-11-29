import asyncio

import pytest

from app.answering.models import ConversationMessage
from app.answering.provider import GenerationResult, ProviderTokenUsage
from app.retrieval.query import (
    QueryTransformationError,
    QueryTransformDraft,
    QueryTransformer,
    normalize_query,
)


class FakeProvider:
    def __init__(self, output):
        self.output = output
        self.requests = []

    async def generate(self, request, response_model):
        self.requests.append((request, response_model))
        return self.output

    async def aclose(self):
        return None


def test_normalization_is_deterministic_without_provider_calls():
    provider = FakeProvider(QueryTransformDraft(search_queries=["unexpected"]))
    transformer = QueryTransformer(provider)

    result = asyncio.run(transformer.transform("  What   is Qwen3-Embedding-0.6B?  "))

    assert normalize_query("  A\tB  ") == "A B"
    assert result.search_queries == ["What is Qwen3-Embedding-0.6B?"]
    assert result.transformed is False
    assert provider.requests == []


def test_follow_up_rewrite_uses_history_only_when_reference_is_detected():
    provider = FakeProvider(
        QueryTransformDraft(search_queries=["How does cosine ranking work?"])
    )
    transformer = QueryTransformer(provider)
    history = [
        ConversationMessage(role="user", content="What is vector search?"),
        ConversationMessage(role="assistant", content="It ranks embedded chunks."),
    ]

    result = asyncio.run(transformer.transform("How does it work?", history))

    assert result.transformed is True
    assert result.reason == "conversation_follow_up"
    assert result.search_queries == ["How does cosine ranking work?"]
    request, response_model = provider.requests[0]
    assert response_model is QueryTransformDraft
    assert "vector search" in request.messages[0].content


def test_query_history_is_bounded_by_recent_message_count_and_characters():
    provider = FakeProvider(QueryTransformDraft(search_queries=["rewritten"]))
    transformer = QueryTransformer(
        provider,
        max_history_messages=2,
        max_history_characters=12,
    )
    history = [
        ConversationMessage(role="user", content="older context"),
        ConversationMessage(role="assistant", content="A long response " * 4),
    ]

    result = asyncio.run(transformer.transform("What does it mean?", history))

    assert result.transformed is False
    assert provider.requests == []


def test_multi_part_question_can_be_decomposed_into_unique_searches():
    provider = FakeProvider(
        QueryTransformDraft(
            search_queries=[
                "How does dense retrieval work?",
                "How does lexical retrieval work?",
            ]
        )
    )

    result = asyncio.run(
        QueryTransformer(provider).transform(
            "Compare dense retrieval and lexical retrieval?"
        )
    )

    assert result.reason == "multi_part"
    assert result.search_queries == [
        "How does dense retrieval work?",
        "How does lexical retrieval work?",
    ]


def test_retrieval_correction_forces_one_rewrite():
    provider = FakeProvider(
        QueryTransformDraft(search_queries=["normalized query alternative"])
    )

    result = asyncio.run(
        QueryTransformer(provider).rewrite_for_retrieval("normalized query")
    )

    assert result.reason == "retrieval_correction"
    assert result.transformed is True
    assert result.search_queries == ["normalized query alternative"]


def test_query_rewrite_retains_provider_token_usage_for_observability():
    provider = FakeProvider(
        GenerationResult[QueryTransformDraft](
            output=QueryTransformDraft(search_queries=["standalone query"]),
            usage=ProviderTokenUsage(input_tokens=41, output_tokens=8),
        )
    )
    history = [
        ConversationMessage(role="user", content="What is vector search?"),
        ConversationMessage(role="assistant", content="It ranks chunks."),
    ]

    result = asyncio.run(
        QueryTransformer(provider).transform("What does it use?", history)
    )

    assert result.provider_input_tokens == 41
    assert result.provider_output_tokens == 8


def test_non_decomposition_rewrite_rejects_multiple_queries():
    provider = FakeProvider(
        QueryTransformDraft(search_queries=["first question", "second question"])
    )

    with pytest.raises(QueryTransformationError, match="exactly one"):
        asyncio.run(QueryTransformer(provider).rewrite_for_retrieval("question"))
