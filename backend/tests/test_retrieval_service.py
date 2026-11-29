import asyncio
from uuid import uuid4

import numpy as np

from app.retrieval.config import RetrievalConfig
from app.retrieval.service import TranscriptRetrievalService


class FakeEmbeddingService:
    def embed_query(self, query):
        assert query == "What is vector search?"
        return np.ones(1024, dtype=np.float32)


class FakeRepository:
    arguments = None

    @classmethod
    async def search_similar(cls, **kwargs):
        cls.arguments = kwargs
        return []


def test_retrieval_embeds_query_and_forwards_course_and_limits():
    course_id = uuid4()
    lesson_id = uuid4()
    session = object()
    service = TranscriptRetrievalService(
        embedding_service=FakeEmbeddingService(),
        config=RetrievalConfig(top_k=8),
        repository=FakeRepository,
    )

    results = asyncio.run(
        service.search(
            session=session,
            course_id=course_id,
            query="What is vector search?",
            lesson_id=lesson_id,
        )
    )

    assert results == []
    assert FakeRepository.arguments["session"] is session
    assert FakeRepository.arguments["course_id"] == course_id
    assert FakeRepository.arguments["lesson_id"] == lesson_id
    assert FakeRepository.arguments["top_k"] == 8
    assert FakeRepository.arguments["query_embedding"].shape == (1024,)
