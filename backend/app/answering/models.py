from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ConversationMessage(BaseModel):
    """A prior user or assistant turn supplied by the calling application."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    role: Literal["user", "assistant"]
    content: str

    @model_validator(mode="after")
    def validate_content(self):
        if not self.content.strip():
            raise ValueError("Conversation message content cannot be empty.")
        return self


class AnswerSectionDraft(BaseModel):
    """Untrusted model-generated section with chunk IDs only."""

    model_config = ConfigDict(extra="forbid")

    heading: str
    content: str
    source_chunk_ids: list[str]


class AnswerDraft(BaseModel):
    """Untrusted structured output returned by an LLM provider."""

    model_config = ConfigDict(extra="forbid")

    answer: str
    source_chunk_ids: list[str]
    sections: list[AnswerSectionDraft]
    abstained: bool


class SourceReference(BaseModel):
    """Verified source metadata copied from retrieved database results."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk_id: UUID
    course_id: UUID
    course_title: str
    section_id: UUID
    section_title: str
    lesson_id: UUID
    lesson_title: str
    start_ms: int = Field(ge=0)
    end_ms: int = Field(gt=0)
    source_cue_sequences: list[int]
    chunk_metadata: dict[str, Any]
    excerpt: str = ""

    @model_validator(mode="after")
    def validate_timestamp_range(self):
        if self.end_ms <= self.start_ms:
            raise ValueError("Source end timestamp must exceed its start timestamp.")
        return self


class GroundedAnswerSection(BaseModel):
    """Answer section with verified source references."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    heading: str
    content: str
    sources: list[SourceReference]


class GroundedAnswer(BaseModel):
    """Public answer with backend-verified lesson and timestamp references."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    answer: str
    sources: list[SourceReference]
    sections: list[GroundedAnswerSection]
    abstained: bool
