from pydantic import ValidationError
from webvtt import WebVTT

from app.ingestion.models import ParsedTranscript, SubtitleCue
from app.ingestion.parsers.errors import SubtitleParsingError


def normalize_transcript(
    document: WebVTT,
    source_format: str,
) -> ParsedTranscript:
    """
    Convert parsed subtitle captions into CourseLens models.
    """

    # Do not silently accept files with skipped malformed blocks.
    if document.parse_issues:
        issues = "; ".join(
            f"Line {issue.line}: {issue.message}" for issue in document.parse_issues[:5]
        )

        raise SubtitleParsingError(f"Subtitle file contains malformed blocks: {issues}")

    cues = []

    for sequence, caption in enumerate(document.captions, start=1):
        text = caption.text.strip()

        # Empty subtitle cues provide no useful retrieval content.
        if not text:
            continue

        settings = str(caption.settings).strip() or None

        try:
            cue = SubtitleCue(
                sequence=sequence,
                start_ms=caption.start_in_milliseconds,
                end_ms=caption.end_in_milliseconds,
                text=text,
                identifier=caption.identifier,
                settings=settings,
            )

        except ValidationError as exc:
            raise SubtitleParsingError(
                f"Invalid subtitle cue at sequence {sequence}"
            ) from exc

        cues.append(cue)

    if not cues:
        raise SubtitleParsingError("No usable subtitle cues were found in the file.")

    return ParsedTranscript(
        source_format=source_format,
        cues=cues,
    )
