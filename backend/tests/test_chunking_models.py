import pytest
from pydantic import ValidationError

from app.ingestion.chunking.models import (
    ChunkingConfig,
    TranscriptChunk,
)


def test_default_chunking_config():
    config = ChunkingConfig()

    assert config.target_tokens == 250
    assert config.max_tokens == 350
    assert config.overlap_tokens == 40
    assert config.max_duration_ms == 90_000


def test_chunking_config_rejects_invalid_token_range():
    with pytest.raises(ValidationError):
        ChunkingConfig(
            target_tokens=400,
            max_tokens=350,
        )


def test_chunking_config_rejects_invalid_overlap():
    with pytest.raises(ValidationError):
        ChunkingConfig(
            target_tokens=250,
            max_tokens=350,
            overlap_tokens=250,
        )


def test_valid_transcript_chunk():
    chunk = TranscriptChunk(
        chunk_index=0,
        start_ms=0,
        end_ms=12_000,
        text="Node.js is a JavaScript runtime.",
        token_count=45,
        source_cue_sequences=[1, 2, 3],
    )

    assert chunk.chunk_index == 0
    assert chunk.start_ms == 0
    assert chunk.end_ms == 12_000
    assert chunk.token_count == 45
    assert chunk.source_cue_sequences == [1, 2, 3]


def test_transcript_chunk_rejects_invalid_timestamp():
    with pytest.raises(ValidationError):
        TranscriptChunk(
            chunk_index=0,
            start_ms=12_000,
            end_ms=0,
            text="Node.js is a JavaScript runtime.",
            token_count=45,
            source_cue_sequences=[1],
        )


def test_transcript_chunk_rejects_empty_text():
    with pytest.raises(ValidationError):
        TranscriptChunk(
            chunk_index=0,
            start_ms=0,
            end_ms=12_000,
            text="   ",
            token_count=45,
            source_cue_sequences=[1],
        )


def test_transcript_chunk_rejects_invalid_source_sequences():
    with pytest.raises(ValidationError):
        TranscriptChunk(
            chunk_index=0,
            start_ms=0,
            end_ms=12_000,
            text="Node.js is a JavaScript runtime.",
            token_count=45,
            source_cue_sequences=[1, 3, 2],
        )
