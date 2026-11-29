from pathlib import Path

import pytest

from app.ingestion.chunking import ChunkingConfig, TranscriptChunker
from app.ingestion.parsers import parse_srt, parse_vtt

FIXTURES_DIR = Path(__file__).parent / "fixtures"


class WhitespaceTokenCounter:
    """Deterministic tokenizer for integration testing only."""

    def count_tokens(self, text: str) -> int:
        return len(text.split())


@pytest.mark.parametrize(
    ("filename", "parser"),
    [
        ("sample_course.srt", parse_srt),
        ("sample_course.vtt", parse_vtt),
    ],
)
def test_transcript_can_be_parsed_and_chunked(filename, parser):
    fixture_path = FIXTURES_DIR / filename

    content = fixture_path.read_text(encoding="utf-8")

    transcript = parser(content)

    config = ChunkingConfig(
        target_tokens=8,
        max_tokens=12,
        overlap_tokens=0,
        max_duration_ms=30_000,
    )

    chunker = TranscriptChunker(
        token_counter=WhitespaceTokenCounter(),
        config=config,
    )

    chunks = chunker.chunk(transcript)

    assert len(chunks) == 3

    assert [chunk.chunk_index for chunk in chunks] == [0, 1, 2]

    represented_cues = [
        sequence for chunk in chunks for sequence in chunk.source_cue_sequences
    ]

    # Every subtitle cue must be represented exactly once
    # when overlap is disabled.
    assert represented_cues == [1, 2, 3]

    assert all(chunk.token_count <= config.max_tokens for chunk in chunks)

    for chunk, original_cue in zip(
        chunks,
        transcript.cues,
        strict=True,
    ):
        assert chunk.start_ms == original_cue.start_ms
        assert chunk.end_ms == original_cue.end_ms


@pytest.mark.parametrize(
    ("filename", "parser"),
    [
        ("sample_course.srt", parse_srt),
        ("sample_course.vtt", parse_vtt),
    ],
)
def test_chunk_text_preserves_original_transcript_content(
    filename,
    parser,
):
    fixture_path = FIXTURES_DIR / filename

    transcript = parser(fixture_path.read_text(encoding="utf-8"))

    config = ChunkingConfig(
        target_tokens=8,
        max_tokens=12,
        overlap_tokens=0,
        max_duration_ms=30_000,
    )

    chunker = TranscriptChunker(
        WhitespaceTokenCounter(),
        config,
    )

    chunks = chunker.chunk(transcript)

    reconstructed_text = " ".join(chunk.text for chunk in chunks)

    for cue in transcript.cues:
        # Each original cue's complete text must be present.
        normalized_cue_text = " ".join(cue.text.split())

        assert normalized_cue_text in reconstructed_text


def test_chunker_preserves_overlapping_source_timestamps():
    transcript = parse_srt(
        """
1
00:00:00,800 --> 00:00:02,400
First segment.

2
00:00:02,200 --> 00:00:04,900
Second segment.
"""
    )

    config = ChunkingConfig(
        target_tokens=3,
        max_tokens=5,
        overlap_tokens=0,
    )

    chunker = TranscriptChunker(
        WhitespaceTokenCounter(),
        config,
    )

    chunks = chunker.chunk(transcript)

    assert len(chunks) == 2

    assert chunks[0].start_ms == 800
    assert chunks[0].end_ms == 2400

    assert chunks[1].start_ms == 2200
    assert chunks[1].end_ms == 4900

    # The source captions overlap by 200 milliseconds.
    assert chunks[1].start_ms < chunks[0].end_ms


def test_chunker_preserves_vtt_source_identifiers_and_settings():
    transcript = parse_vtt(
        """WEBVTT

chapter-cue
00:00:00.000 --> 00:00:02.000 align:start
Content with a source cue identifier.
"""
    )
    chunks = TranscriptChunker(
        WhitespaceTokenCounter(),
        ChunkingConfig(target_tokens=20, max_tokens=25, overlap_tokens=0),
    ).chunk(transcript)

    assert chunks[0].chunk_metadata == {
        "source_format": "vtt",
        "language": None,
        "source_cues": [
            {
                "sequence": 1,
                "identifier": "chapter-cue",
                "settings": "align:start",
            }
        ],
    }
