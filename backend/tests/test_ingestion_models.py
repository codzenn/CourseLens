import pytest
from pydantic import ValidationError

from app.ingestion.models import ParsedTranscript, SubtitleCue


def test_valid_subtitle_cue():
    cue = SubtitleCue(
        sequence=1,
        start_ms=1200,
        end_ms=4500,
        text="Welcome to Node.js.",
    )

    assert cue.sequence == 1
    assert cue.start_ms == 1200
    assert cue.end_ms == 4500
    assert cue.text == "Welcome to Node.js."


def test_subtitle_cue_rejects_negative_timestamp():
    with pytest.raises(ValidationError):
        SubtitleCue(
            sequence=1,
            start_ms=-100,
            end_ms=4500,
            text="Welcome to Node.js.",
        )


def test_subtitle_cue_rejects_invalid_time_range():
    with pytest.raises(ValidationError):
        SubtitleCue(
            sequence=1,
            start_ms=4500,
            end_ms=1200,
            text="Welcome to Node.js.",
        )


def test_subtitle_cue_rejects_empty_text():
    with pytest.raises(ValidationError):
        SubtitleCue(
            sequence=1,
            start_ms=1200,
            end_ms=4500,
            text="   ",
        )


def test_parsed_transcript():
    transcript = ParsedTranscript(
        source_format="srt",
        cues=[
            SubtitleCue(
                sequence=1,
                start_ms=1200,
                end_ms=4500,
                text="Welcome to Node.js.",
            )
        ],
    )

    assert transcript.source_format == "srt"
    assert len(transcript.cues) == 1


def test_parsed_transcript_rejects_empty_cues():
    with pytest.raises(ValidationError):
        ParsedTranscript(
            source_format="vtt",
            cues=[],
        )
