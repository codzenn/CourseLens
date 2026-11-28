from pathlib import Path

import pytest

from app.ingestion.parsers import parse_subtitle
from app.ingestion.parsers.errors import SubtitleParsingError
from app.ingestion.parsers.vtt_parser import parse_vtt

VTT_SAMPLE = """\
WEBVTT

chapter-one
00:00:01.200 --> 00:00:04.500 line:0 align:start
Welcome to <b>Node.js</b>.
Let's get started.

00:00:04.600 --> 00:00:08.000
Node.js is a JavaScript runtime environment.
"""


def test_parse_vtt_successfully():
    transcript = parse_vtt(VTT_SAMPLE)

    assert transcript.source_format == "vtt"
    assert len(transcript.cues) == 2

    first_cue = transcript.cues[0]

    assert first_cue.sequence == 1
    assert first_cue.start_ms == 1200
    assert first_cue.end_ms == 4500
    assert first_cue.identifier == "chapter-one"


def test_parse_vtt_preserves_cue_settings():
    transcript = parse_vtt(VTT_SAMPLE)

    first_cue = transcript.cues[0]

    assert first_cue.settings is not None
    assert "line:0" in first_cue.settings
    assert "align:start" in first_cue.settings


def test_parse_vtt_removes_formatting_tags():
    transcript = parse_vtt(VTT_SAMPLE)

    first_cue = transcript.cues[0]

    assert "<b>" not in first_cue.text
    assert "</b>" not in first_cue.text

    assert "Node.js" in first_cue.text


def test_parse_vtt_rejects_empty_content():
    with pytest.raises(SubtitleParsingError):
        parse_vtt("")


def test_parse_vtt_rejects_malformed_timestamps():
    malformed_vtt = """\
WEBVTT

00:00:XX.000 --> 00:00:04.500
Invalid timestamp.
"""

    with pytest.raises(SubtitleParsingError):
        parse_vtt(malformed_vtt)


def test_unified_parser_accepts_vtt_extension():
    transcript = parse_subtitle(
        content=VTT_SAMPLE,
        source_format=".vtt",
    )

    assert transcript.source_format == "vtt"


def test_parse_realistic_vtt_fixture():
    fixture_path = Path(__file__).parent / "fixtures" / "sample_course.vtt"

    content = fixture_path.read_text(encoding="utf-8")

    transcript = parse_vtt(content)

    assert transcript.source_format == "vtt"
    assert len(transcript.cues) == 3

    first_cue = transcript.cues[0]

    assert first_cue.identifier == "intro"
    assert first_cue.start_ms == 800
    assert first_cue.end_ms == 2400

    assert "CourseLens" in first_cue.text
    assert "<b>" not in first_cue.text

    # Ensure VTT cue settings survive normalization.
    assert first_cue.settings is not None
    assert "line:0" in first_cue.settings

    second_cue = transcript.cues[1]

    # Overlapping captions must not be discarded.
    assert second_cue.start_ms == 2200
    assert second_cue.start_ms < first_cue.end_ms

    assert "retrieval-augmented generation" in (second_cue.text)

    third_cue = transcript.cues[2]

    # Multiline subtitle content should remain available.
    assert "First, let's understand" in third_cue.text
    assert "the data flow." in third_cue.text
