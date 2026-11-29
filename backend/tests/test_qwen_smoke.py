import os

import numpy as np
import pytest

from app.embeddings.config import EMBEDDING_DIMENSION, EmbeddingConfig
from app.embeddings.service import QwenEmbeddingService
from app.ingestion.chunking import ChunkingConfig, TranscriptChunker
from app.ingestion.models import ParsedTranscript, SubtitleCue


@pytest.mark.skipif(
    os.getenv("COURSELENS_RUN_QWEN_SMOKE") != "1",
    reason="Set COURSELENS_RUN_QWEN_SMOKE=1 to run real Qwen inference",
)
def test_real_qwen_model_tokenizer_and_embeddings():
    service = QwenEmbeddingService(EmbeddingConfig(device="auto"))
    document = "Neural retrievers compare questions with course passages."
    query = "How does semantic retrieval find passages?"

    document_embedding = service.embed_documents([document])
    query_embedding = service.embed_query(query)

    assert document_embedding.shape == (1, EMBEDDING_DIMENSION)
    assert query_embedding.shape == (EMBEDDING_DIMENSION,)
    assert np.isfinite(document_embedding).all()
    assert np.isfinite(query_embedding).all()
    assert np.linalg.norm(document_embedding[0]) == pytest.approx(1.0, abs=1e-6)
    assert np.linalg.norm(query_embedding) == pytest.approx(1.0, abs=1e-6)
    assert service.token_counter.count_tokens(document) > 0

    transcript = ParsedTranscript(
        source_format="srt",
        cues=[
            SubtitleCue(
                sequence=12,
                start_ms=1000,
                end_ms=5000,
                identifier="source-cue-12",
                text=(
                    "Neural retrievers compare questions with course passages. "
                    "The matching process uses semantic representations."
                ),
            )
        ],
    )
    chunks = TranscriptChunker(
        token_counter=service.token_counter,
        config=ChunkingConfig(
            target_tokens=10,
            max_tokens=16,
            overlap_tokens=0,
        ),
    ).chunk(transcript)

    assert chunks
    assert all(
        chunk.token_count == service.token_counter.count_tokens(chunk.text)
        for chunk in chunks
    )
    assert all(chunk.token_count <= 16 for chunk in chunks)
    assert all(chunk.source_cue_sequences == [12] for chunk in chunks)
