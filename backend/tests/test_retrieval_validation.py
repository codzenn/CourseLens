from uuid import uuid4

import numpy as np
import pytest

from app.repositories.transcript_chunk_repository import (
    TranscriptChunkRepository,
)


def test_valid_query_embedding():
    vector = np.ones(1024, dtype=np.float32)

    result = TranscriptChunkRepository._validate_query_embedding(vector)

    assert len(result) == 1024


def test_rejects_wrong_embedding_dimensions():
    vector = np.ones(768, dtype=np.float32)

    with pytest.raises(ValueError, match="Expected query embedding shape"):
        TranscriptChunkRepository._validate_query_embedding(vector)


def test_rejects_non_finite_query_embedding():
    vector = np.ones(1024, dtype=np.float32)
    vector[0] = np.nan

    with pytest.raises(ValueError, match="invalid numerical values"):
        TranscriptChunkRepository._validate_query_embedding(vector)


def test_rejects_zero_length_query_embedding():
    vector = np.zeros(1024, dtype=np.float32)

    with pytest.raises(ValueError, match="zero-length"):
        TranscriptChunkRepository._validate_query_embedding(vector)


def test_rejects_non_normalized_stored_embeddings():
    vectors = np.zeros((1, 1024), dtype=np.float32)
    vectors[0, 0] = 2.0

    with pytest.raises(ValueError, match="L2-normalized"):
        TranscriptChunkRepository._validate_embeddings(vectors, expected_count=1)


def test_accepts_normalized_stored_embeddings():
    vectors = np.zeros((1, 1024), dtype=np.float32)
    vectors[0, 0] = 1.0

    assert TranscriptChunkRepository._validate_embeddings(vectors, 1).shape == (
        1,
        1024,
    )


def test_accepts_valid_top_k_boundaries():
    TranscriptChunkRepository._validate_top_k(1)
    TranscriptChunkRepository._validate_top_k(100)


@pytest.mark.parametrize("top_k", [0, 101, True])
def test_rejects_invalid_top_k(top_k):
    with pytest.raises(ValueError, match="top_k"):
        TranscriptChunkRepository._validate_top_k(top_k)


def test_course_scope_is_required_and_uuid_validated():
    with pytest.raises(TypeError, match="course_id"):
        TranscriptChunkRepository._validate_scope(None, None)

    with pytest.raises(TypeError, match="lesson_id"):
        TranscriptChunkRepository._validate_scope(
            uuid4(),
            "not-a-uuid",
        )
