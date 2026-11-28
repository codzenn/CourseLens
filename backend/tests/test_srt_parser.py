from pathlib import Path

import pytest

from app.ingestion.parsers import parse_subtitle
from app.ingestion.parsers.errors import SubtitleParsingError
from app.ingestion.parsers.srt_parser import parse_srt

SRT_SAMPLE = """\
1
00:00:01,200 --> 00:00:04,500
Welcome to Node.js.
Let's get started.

2
00:00:04,600 --> 00:00:08,000
Node.js is a JavaScript runtime environment.
"""


def test_parse_srt_successfully():
    transcript = parse_srt(SRT_SAMPLE)

    assert transcript.source_format == "srt"
    assert len(transcript.cues) == 2

    first_cue = transcript.cues[0]

    assert first_cue.sequence == 1
    assert first_cue.start_ms == 1200
    assert first_cue.end_ms == 4500
    assert "Welcome to Node.js." in first_cue.text


def test_parse_srt_multiline_caption():
    transcript = parse_srt(SRT_SAMPLE)

    first_cue = transcript.cues[0]

    assert "Welcome to Node.js." in first_cue.text
    assert "Let's get started." in first_cue.text


def test_parse_srt_rejects_empty_content():
    with pytest.raises(SubtitleParsingError):
        parse_srt("")


def test_parse_srt_rejects_malformed_content():
    malformed_srt = """\
1
00:00:XX --> 00:00:04,500
Invalid subtitle.
"""

    with pytest.raises(SubtitleParsingError):
        parse_srt(malformed_srt)


def test_unified_parser_accepts_srt_extension():
    transcript = parse_subtitle(
        content=SRT_SAMPLE,
        source_format=".srt",
    )

    assert transcript.source_format == "srt"


def test_parse_realistic_srt_fixture():
    fixture_path = Path(__file__).parent / "fixtures" / "sample_course.srt"

    content = fixture_path.read_text(encoding="utf-8")

    transcript = parse_srt(content)

    assert transcript.source_format == "srt"
    assert len(transcript.cues) == 3

    assert transcript.cues[0].start_ms == 800
    assert transcript.cues[0].end_ms == 2400

    # Overlapping captions must be preserved.
    assert transcript.cues[1].start_ms == 2200
    assert transcript.cues[1].start_ms < transcript.cues[0].end_ms

    assert "retrieval-augmented generation" in (transcript.cues[1].text)
