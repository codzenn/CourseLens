from typing import Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class ChunkingConfig(BaseModel):
    """Configuration for transcript chunk generation."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    target_tokens: int = Field(default=250, gt=0)

    max_tokens: int = Field(default=350, gt=0)

    overlap_tokens: int = Field(default=40, ge=0)

    max_duration_ms: int = Field(default=90_000, gt=0)

    @model_validator(mode="after")
    def validate_chunking_parameters(self):
        if self.target_tokens > self.max_tokens:
            raise ValueError("Target tokens cannot exceed maximum tokens")

        if self.overlap_tokens >= self.target_tokens:
            raise ValueError("Overlap tokens must be smaller than target tokens")

        return self


class TranscriptChunk(BaseModel):
    """Represents a timestamped transcript chunk."""

    model_config = ConfigDict(extra="forbid")

    chunk_index: int = Field(ge=0)

    start_ms: int = Field(ge=0)

    end_ms: int = Field(gt=0)

    text: str

    token_count: int = Field(gt=0)

    source_cue_sequences: list[int] = Field(min_length=1)

    chunk_metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Chunk text cannot be empty")

        return value

    @field_validator("source_cue_sequences")
    @classmethod
    def validate_source_sequences(
        cls,
        value: list[int],
    ) -> list[int]:
        if any(sequence < 1 for sequence in value):
            raise ValueError("Source cue sequences must be positive")

        if value != sorted(set(value)):
            raise ValueError("Source cue sequences must be unique and ordered")

        return value

    @model_validator(mode="after")
    def validate_timestamp_range(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("Chunk end timestamp must exceed start timestamp")

        return self
