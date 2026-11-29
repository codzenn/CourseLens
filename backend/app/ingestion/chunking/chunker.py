import re
from dataclasses import dataclass

from app.ingestion.chunking.errors import ChunkingError
from app.ingestion.chunking.models import ChunkingConfig, TranscriptChunk
from app.ingestion.chunking.tokenizer import TokenCounter
from app.ingestion.models import ParsedTranscript

SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class TextUnit:
    """An internal sentence-level unit with source information."""

    text: str
    start_ms: int
    end_ms: int
    cue_sequence: int
    cue_identifier: str | None
    cue_settings: str | None


class TranscriptChunker:
    """Creates timestamp-aware chunks from parsed transcripts."""

    def __init__(
        self,
        token_counter: TokenCounter,
        config: ChunkingConfig | None = None,
    ) -> None:
        self.token_counter = token_counter
        self.config = config or ChunkingConfig()

    def _count_tokens(self, text: str) -> int:
        """Count tokens and validate the tokenizer response."""

        try:
            count = self.token_counter.count_tokens(text)
        except Exception as exc:
            raise ChunkingError("Token counting failed.") from exc

        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise ChunkingError("Token counter must return a positive integer.")

        return count

    def _split_oversized_sentence(
        self,
        sentence: str,
    ) -> list[str]:
        """Split oversized sentences at whitespace boundaries."""

        fragments: list[str] = []
        current_words: list[str] = []

        for word in sentence.split():
            candidate = " ".join([*current_words, word])

            if self._count_tokens(candidate) <= self.config.max_tokens:
                current_words.append(word)
                continue

            if not current_words:
                raise ChunkingError("A single word exceeds the maximum token limit.")

            fragments.append(" ".join(current_words))
            current_words = [word]

            if self._count_tokens(word) > self.config.max_tokens:
                raise ChunkingError("A single word exceeds the maximum token limit.")

        if current_words:
            fragments.append(" ".join(current_words))

        return fragments

    def _build_units(
        self,
        transcript: ParsedTranscript,
    ) -> list[TextUnit]:
        """Convert subtitle cues into sentence-level units."""

        units: list[TextUnit] = []

        ordered_cues = sorted(
            transcript.cues,
            key=lambda cue: cue.sequence,
        )

        for cue in ordered_cues:
            normalized_text = " ".join(cue.text.split())

            sentences = [
                sentence.strip()
                for sentence in SENTENCE_BOUNDARY.split(normalized_text)
                if sentence.strip()
            ]

            for sentence in sentences:
                fragments = (
                    [sentence]
                    if self._count_tokens(sentence) <= self.config.max_tokens
                    else self._split_oversized_sentence(sentence)
                )

                for fragment in fragments:
                    units.append(
                        TextUnit(
                            text=fragment,
                            start_ms=cue.start_ms,
                            end_ms=cue.end_ms,
                            cue_sequence=cue.sequence,
                            cue_identifier=cue.identifier,
                            cue_settings=cue.settings,
                        )
                    )

        return units

    @staticmethod
    def _join_text(units: list[TextUnit]) -> str:
        return " ".join(unit.text for unit in units)

    @staticmethod
    def _duration_ms(units: list[TextUnit]) -> int:
        earliest_start = min(unit.start_ms for unit in units)
        latest_end = max(unit.end_ms for unit in units)

        return latest_end - earliest_start

    def _create_chunk(
        self,
        chunk_index: int,
        units: list[TextUnit],
        transcript: ParsedTranscript,
    ) -> TranscriptChunk:
        text = self._join_text(units)
        source_cues = {
            unit.cue_sequence: {
                "sequence": unit.cue_sequence,
                "identifier": unit.cue_identifier,
                "settings": unit.cue_settings,
            }
            for unit in units
        }

        return TranscriptChunk(
            chunk_index=chunk_index,
            start_ms=min(unit.start_ms for unit in units),
            end_ms=max(unit.end_ms for unit in units),
            text=text,
            token_count=self._count_tokens(text),
            source_cue_sequences=sorted({unit.cue_sequence for unit in units}),
            chunk_metadata={
                "source_format": transcript.source_format,
                "language": transcript.language,
                "source_cues": [
                    source_cues[sequence] for sequence in sorted(source_cues)
                ],
            },
        )

    def _find_overlap_start(
        self,
        units: list[TextUnit],
        chunk_start: int,
        chunk_end: int,
    ) -> int:
        """Find a safe suffix for the next chunk."""

        overlap_target = self.config.overlap_tokens

        if overlap_target == 0 or chunk_end - chunk_start <= 1:
            return chunk_end

        overlap_start = chunk_end

        # Select a suffix without repeating the entire previous chunk.
        while overlap_start > chunk_start + 1:
            overlap_start -= 1

            suffix = units[overlap_start:chunk_end]

            if self._count_tokens(self._join_text(suffix)) >= overlap_target:
                break
        else:
            return chunk_end

        # Ensure the overlap plus at least one new unit fits.
        while overlap_start < chunk_end:
            suffix = units[overlap_start:chunk_end]

            if self._count_tokens(self._join_text(suffix)) < overlap_target:
                return chunk_end

            candidate = units[overlap_start : chunk_end + 1]

            candidate_tokens = self._count_tokens(self._join_text(candidate))

            candidate_duration = self._duration_ms(candidate)

            if (
                candidate_tokens <= self.config.max_tokens
                and candidate_duration <= self.config.max_duration_ms
            ):
                return overlap_start

            overlap_start += 1

        return chunk_end

    def chunk(
        self,
        transcript: ParsedTranscript,
    ) -> list[TranscriptChunk]:
        """Generate timestamp-aware transcript chunks."""

        units = self._build_units(transcript)

        if not units:
            raise ChunkingError("Transcript contains no usable text units.")

        chunks: list[TranscriptChunk] = []

        start_index = 0
        previous_end_index: int | None = None

        while start_index < len(units):
            current_units: list[TextUnit] = []
            cursor = start_index

            while cursor < len(units):
                candidate_units = [
                    *current_units,
                    units[cursor],
                ]

                candidate_text = self._join_text(candidate_units)
                candidate_tokens = self._count_tokens(candidate_text)
                candidate_duration = self._duration_ms(candidate_units)

                is_first_new_unit = (
                    previous_end_index is not None and cursor == previous_end_index
                )

                if current_units:
                    if candidate_tokens > self.config.max_tokens:
                        break

                    if candidate_duration > self.config.max_duration_ms:
                        break

                    # Always try to include the first new unit
                    # after the overlap, even if it crosses
                    # the soft target limit.
                    if (
                        candidate_tokens > self.config.target_tokens
                        and not is_first_new_unit
                    ):
                        break

                elif candidate_tokens > self.config.max_tokens:
                    raise ChunkingError(
                        "Unable to create a chunk within the token limit."
                    )
                elif candidate_duration > self.config.max_duration_ms:
                    raise ChunkingError(
                        "A subtitle cue exceeds the maximum chunk duration."
                    )

                current_units.append(units[cursor])
                cursor += 1

            if not current_units:
                raise ChunkingError("Chunking could not make progress.")

            chunks.append(
                self._create_chunk(
                    chunk_index=len(chunks),
                    units=current_units,
                    transcript=transcript,
                )
            )

            if cursor >= len(units):
                break

            next_start = self._find_overlap_start(
                units=units,
                chunk_start=start_index,
                chunk_end=cursor,
            )

            previous_end_index = cursor if next_start < cursor else None

            start_index = next_start

        return chunks
