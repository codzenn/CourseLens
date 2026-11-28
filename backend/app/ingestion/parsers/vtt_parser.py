import webvtt

from app.ingestion.models import ParsedTranscript
from app.ingestion.parsers.common import normalize_transcript
from app.ingestion.parsers.errors import SubtitleParsingError


def parse_vtt(content: str) -> ParsedTranscript:
    """
    Parse WebVTT subtitle content into a normalized transcript.
    """

    if not isinstance(content, str) or not content.strip():
        raise SubtitleParsingError("VTT content cannot be empty.")

    # Handle a UTF-8 BOM if the text was decoded from a file.
    content = content.removeprefix("\ufeff")

    try:
        document = webvtt.from_string(
            content,
            format="vtt",
            strict=True,
        )

    except (ValueError, TypeError) as exc:
        raise SubtitleParsingError("Unable to parse the provided VTT content.") from exc

    return normalize_transcript(
        document=document,
        source_format="vtt",
    )
