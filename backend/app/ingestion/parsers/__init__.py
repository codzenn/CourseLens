from app.ingestion.models import ParsedTranscript
from app.ingestion.parsers.errors import SubtitleParsingError
from app.ingestion.parsers.srt_parser import parse_srt
from app.ingestion.parsers.vtt_parser import parse_vtt


def parse_subtitle(
    content: str,
    source_format: str,
) -> ParsedTranscript:
    """
    Route subtitle content to the appropriate parser.
    """

    normalized_format = source_format.strip().lower().removeprefix(".")

    if normalized_format == "srt":
        return parse_srt(content)

    if normalized_format in {"vtt", "webvtt"}:
        return parse_vtt(content)

    raise SubtitleParsingError(f"Unsupported subtitle format: {source_format}")


__all__ = [
    "SubtitleParsingError",
    "parse_srt",
    "parse_subtitle",
    "parse_vtt",
]
