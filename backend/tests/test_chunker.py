import pytest

from app.ingestion.chunking import (
    ChunkingConfig,
    ChunkingError,
    TranscriptChunker,
)
from app.ingestion.models import ParsedTranscript, SubtitleCue


class WhitespaceTokenCounter:
    """
    Deterministic token counter for unit testing only.

    This is NOT a production tokenizer.
    """

    def count_tokens(self, text: str) -> int:
        return len(text.split())


class CharacterTokenCounter:
    """Test double used to simulate an oversized word."""

    def count_tokens(self, text: str) -> int:
        return len(text)


class InvalidTokenCounter:
    """Test double used to verify tokenizer validation."""

    def count_tokens(self, text: str) -> int:
        return 0


def create_transcript(
    entries: list[tuple[int, int, str]],
) -> ParsedTranscript:
    cues = [
        SubtitleCue(
            sequence=index,
            start_ms=start,
            end_ms=end,
            text=text,
        )
        for index, (start, end, text) in enumerate(entries, start=1)
    ]

    return ParsedTranscript(
        source_format="srt",
        cues=cues,
    )


def test_chunker_groups_related_sentences():
    transcript = create_transcript(
        [
            (1000, 3000, "Node.js is a runtime."),
            (3000, 6000, "It executes JavaScript outside browsers."),
        ]
    )

    config = ChunkingConfig(
        target_tokens=20,
        max_tokens=25,
        overlap_tokens=0,
    )

    chunker = TranscriptChunker(
        token_counter=WhitespaceTokenCounter(),
        config=config,
    )

    chunks = chunker.chunk(transcript)

    assert len(chunks) == 1

    assert chunks[0].source_cue_sequences == [1, 2]
    assert chunks[0].start_ms == 1000
    assert chunks[0].end_ms == 6000


def test_chunker_respects_target_token_limit():
    transcript = create_transcript(
        [
            (0, 3000, "Node.js is a runtime."),
            (3000, 6000, "It executes JavaScript outside browsers."),
        ]
    )

    config = ChunkingConfig(
        target_tokens=8,
        max_tokens=10,
        overlap_tokens=0,
    )

    chunker = TranscriptChunker(
        WhitespaceTokenCounter(),
        config,
    )

    chunks = chunker.chunk(transcript)

    assert len(chunks) == 2

    assert all(chunk.token_count <= config.max_tokens for chunk in chunks)


def test_chunker_applies_context_overlap():
    transcript = create_transcript(
        [
            (0, 3000, "Node is a runtime."),
            (3000, 6000, "It executes JavaScript outside browsers."),
            (6000, 9000, "It uses the V8 engine."),
        ]
    )

    config = ChunkingConfig(
        target_tokens=10,
        max_tokens=12,
        overlap_tokens=4,
    )

    chunker = TranscriptChunker(
        WhitespaceTokenCounter(),
        config,
    )

    chunks = chunker.chunk(transcript)

    assert len(chunks) == 2

    # Cue 2 must occur in both chunks.
    assert 2 in chunks[0].source_cue_sequences
    assert 2 in chunks[1].source_cue_sequences

    # The overlap should preserve the original timestamps.
    assert chunks[1].start_ms == 3000

    assert [chunk.chunk_index for chunk in chunks] == [0, 1]


def test_chunker_respects_maximum_duration():
    transcript = create_transcript(
        [
            (0, 2000, "First lecture segment."),
            (3000, 6000, "Second lecture segment."),
        ]
    )

    config = ChunkingConfig(
        target_tokens=20,
        max_tokens=25,
        overlap_tokens=0,
        max_duration_ms=4000,
    )

    chunker = TranscriptChunker(
        WhitespaceTokenCounter(),
        config,
    )

    chunks = chunker.chunk(transcript)

    assert len(chunks) == 2

    assert all(
        chunk.end_ms - chunk.start_ms <= config.max_duration_ms for chunk in chunks
    )


def test_chunker_rejects_an_individual_cue_over_the_duration_limit():
    transcript = create_transcript(
        [
            (0, 2000, "One subtitle cue."),
        ]
    )
    chunker = TranscriptChunker(
        WhitespaceTokenCounter(),
        ChunkingConfig(
            target_tokens=10,
            max_tokens=12,
            overlap_tokens=0,
            max_duration_ms=1000,
        ),
    )

    with pytest.raises(ChunkingError, match="subtitle cue"):
        chunker.chunk(transcript)


def test_chunker_splits_oversized_sentences():
    transcript = create_transcript(
        [
            (
                1000,
                5000,
                "one two three four five six seven eight nine.",
            )
        ]
    )

    config = ChunkingConfig(
        target_tokens=4,
        max_tokens=4,
        overlap_tokens=0,
    )

    chunker = TranscriptChunker(
        WhitespaceTokenCounter(),
        config,
    )

    chunks = chunker.chunk(transcript)

    assert len(chunks) == 3

    assert all(chunk.token_count <= config.max_tokens for chunk in chunks)

    # All fragments must retain their original cue reference.
    assert all(chunk.source_cue_sequences == [1] for chunk in chunks)

    assert all(chunk.start_ms == 1000 and chunk.end_ms == 5000 for chunk in chunks)


def test_chunker_rejects_single_word_exceeding_maximum():
    transcript = create_transcript(
        [
            (0, 1000, "extraordinaryword."),
        ]
    )

    config = ChunkingConfig(
        target_tokens=3,
        max_tokens=4,
        overlap_tokens=0,
    )

    chunker = TranscriptChunker(
        CharacterTokenCounter(),
        config,
    )

    with pytest.raises(ChunkingError):
        chunker.chunk(transcript)


def test_chunker_rejects_invalid_token_counter():
    transcript = create_transcript(
        [
            (0, 1000, "Node.js is a runtime."),
        ]
    )

    chunker = TranscriptChunker(
        InvalidTokenCounter(),
        ChunkingConfig(),
    )

    with pytest.raises(ChunkingError):
        chunker.chunk(transcript)
