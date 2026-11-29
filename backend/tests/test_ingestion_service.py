import asyncio
from types import SimpleNamespace
from typing import ClassVar
from uuid import uuid4

import numpy as np
import pytest

from app.ingestion.chunking import ChunkingConfig
from app.ingestion.models import ParsedTranscript, SubtitleCue
from app.ingestion.service import LessonIngestionService


class WhitespaceTokenCounter:
    def count_tokens(self, text: str) -> int:
        return len(text.split())


class FakeEmbeddingService:
    def __init__(self, fail_on_call: int | None = None):
        self.config = SimpleNamespace(batch_size=2)
        self.token_counter = WhitespaceTokenCounter()
        self.fail_on_call = fail_on_call
        self.calls = []

    def embed_documents(self, texts):
        self.calls.append(texts)
        if len(self.calls) == self.fail_on_call:
            raise RuntimeError("embedding failed")

        vectors = np.zeros((len(texts), 1024), dtype=np.float32)
        vectors[:, 0] = 1.0
        return vectors


class FakeTransaction:
    def __init__(self):
        self.exit_exception = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        self.exit_exception = exc
        return False


class FakeSession:
    def __init__(self):
        self.transaction = FakeTransaction()
        self.statements = []

    def in_transaction(self):
        return False

    def begin(self):
        return self.transaction

    async def execute(self, statement):
        self.statements.append(statement)


class FakeRepository:
    batches: ClassVar[list] = []

    @classmethod
    async def add_many(cls, **kwargs):
        cls.batches.append(kwargs)


def build_transcript():
    return ParsedTranscript(
        source_format="vtt",
        language="en",
        cues=[
            SubtitleCue(
                sequence=index,
                start_ms=(index - 1) * 1000,
                end_ms=(index - 1) * 1000 + 200,
                text=text,
                identifier=f"cue-{index}",
                settings="align:start",
            )
            for index, text in enumerate(
                [
                    "first lesson passage",
                    "second lesson passage",
                    "third lesson passage",
                ],
                start=1,
            )
        ],
    )


def build_service(embedding_service):
    FakeRepository.batches = []
    return LessonIngestionService(
        embedding_service=embedding_service,
        chunking_config=ChunkingConfig(
            target_tokens=3,
            max_tokens=4,
            overlap_tokens=0,
            max_duration_ms=500,
        ),
        repository=FakeRepository,
    )


def test_ingestion_generates_and_persists_configured_embedding_batches():
    embeddings = FakeEmbeddingService()
    session = FakeSession()
    service = build_service(embeddings)

    count = asyncio.run(service.ingest_lesson(session, uuid4(), build_transcript()))

    assert count == 3
    assert [len(call) for call in embeddings.calls] == [2, 1]
    assert [len(batch["chunks"]) for batch in FakeRepository.batches] == [2, 1]
    assert all(
        chunk.chunk_metadata["source_cues"][0]["identifier"] == f"cue-{index}"
        for index, chunk in enumerate(
            [chunk for batch in FakeRepository.batches for chunk in batch["chunks"]],
            start=1,
        )
    )
    assert session.transaction.exit_exception is None


def test_ingestion_propagates_embedding_failure_and_rolls_back():
    embeddings = FakeEmbeddingService(fail_on_call=2)
    session = FakeSession()
    service = build_service(embeddings)

    with pytest.raises(RuntimeError, match="embedding failed"):
        asyncio.run(service.ingest_lesson(session, uuid4(), build_transcript()))

    assert len(FakeRepository.batches) == 1
    assert isinstance(session.transaction.exit_exception, RuntimeError)


def test_ingestion_rejects_non_positive_batch_size():
    with pytest.raises(ValueError, match="batch_size"):
        LessonIngestionService(
            embedding_service=FakeEmbeddingService(),
            batch_size=0,
        )
