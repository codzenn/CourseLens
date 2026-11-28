import webvtt

from app.ingestion.models import ParsedTranscript
from app.ingestion.parsers.common import normalize_transcript
from app.ingestion.parsers.errors import SubtitleParsingError


def parse_srt(content: str) -> ParsedTranscript:
    """
    Parse SRT subtitle content into a normalized transcript.
    """

    if not isinstance(content, str) or not content.strip():
        raise SubtitleParsingError("SRT content cannot be empty.")

    try:
        document = webvtt.from_string(
            content,
            format="srt",
        )

    except (ValueError, TypeError) as exc:
        raise SubtitleParsingError("Unable to parse the provided SRT content.") from exc

    return normalize_transcript(
        document=document,
        source_format="srt",
    )
