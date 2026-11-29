import asyncio
import sys
from types import SimpleNamespace
from uuid import uuid4

import numpy as np

from app.retrieval.reranker import (
    CrossEncoderRerankerConfig,
    SentenceTransformersCrossEncoderReranker,
)
from app.retrieval.schemas import RetrievedChunk


def make_chunk(content: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid4(),
        course_id=uuid4(),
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
        chunk_metadata={"cue_id": "source-1"},
        distance=0.5,
        similarity=0.5,
        fusion_score=0.01,
    )


class FakeCrossEncoder:
    def __init__(self):
        self.pairs = None

    def predict(self, pairs, **kwargs):
        self.pairs = pairs
        return np.array([0.9 if "target" in text else 0.1 for _, text in pairs])


def test_cross_encoder_reranks_and_preserves_chunk_metadata():
    low = make_chunk("unrelated passage")
    high = make_chunk("target passage with evidence")
    model = FakeCrossEncoder()
    reranker = SentenceTransformersCrossEncoderReranker(model=model)

    ranked = asyncio.run(reranker.rerank("target", [low, high], top_k=1))

    assert [chunk.chunk_id for chunk in ranked] == [high.chunk_id]
    assert ranked[0].start_ms == high.start_ms
    assert ranked[0].chunk_metadata == high.chunk_metadata
    assert ranked[0].fusion_score == high.fusion_score
    assert ranked[0].reranker_score == 0.9


def test_empty_candidates_do_not_load_the_reranker_model():
    reranker = SentenceTransformersCrossEncoderReranker()

    assert asyncio.run(reranker.rerank("query", [])) == []
    assert reranker._model is None


def test_cross_encoder_is_initialized_once_and_reused(monkeypatch):
    instances = []

    class Loader:
        def __init__(self, model_name, device):
            instances.append((model_name, device))
            self.model = FakeCrossEncoder()

        def predict(self, *args, **kwargs):
            return self.model.predict(*args, **kwargs)

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(CrossEncoder=Loader),
    )
    reranker = SentenceTransformersCrossEncoderReranker(
        CrossEncoderRerankerConfig(device="cpu")
    )

    assert reranker.model is reranker.model
    assert instances == [("cross-encoder/ms-marco-MiniLM-L6-v2", "cpu")]
