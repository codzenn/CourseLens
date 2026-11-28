from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class SubtitleCue(BaseModel):
    """Represents a single normalized subtitle cue."""

    model_config = ConfigDict(extra="forbid")

    sequence: int = Field(ge=1)

    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)

    text: str

    identifier: str | None = None
    settings: str | None = None

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Subtitle text cannot be empty")

        return value

    @model_validator(mode="after")
    def validate_timestamp_range(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("End timestamp must be greater than start timestamp")

        return self


class ParsedTranscript(BaseModel):
    """Represents a complete normalized subtitle file."""

    model_config = ConfigDict(extra="forbid")

    source_format: Literal["srt", "vtt"]

    cues: list[SubtitleCue] = Field(min_length=1)

    language: str | None = None
