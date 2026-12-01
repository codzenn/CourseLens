from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.answering.models import GroundedAnswer


class APIResponse[T](BaseModel):
    model_config = ConfigDict(extra="forbid")

    data: T


class SectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=255)
    position: int = Field(ge=0)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Section title cannot be empty.")
        return cleaned


class SectionPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=255)
    position: int | None = Field(default=None, ge=0)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Section title cannot be empty.")
        return cleaned

    @model_validator(mode="after")
    def require_patch_value(self):
        if not self.model_fields_set:
            raise ValueError("At least one section field must be provided.")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Section fields cannot be null.")
        return self


class LessonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    title: str
    position: int
    original_filename: str
    source_format: str
    duration_ms: int | None


class SectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    title: str
    position: int
    lessons: list[LessonResponse] = Field(default_factory=list)


class CourseCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "title": "Introduction to Biology",
                    "description": "First-year biology lectures",
                    "sections": [{"title": "Cell Structure", "position": 0}],
                }
            ]
        },
    )

    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    sections: list[SectionCreate] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Course title cannot be empty.")
        return cleaned


class CoursePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Course title cannot be empty.")
        return cleaned

    @model_validator(mode="after")
    def require_patch_value(self):
        if not self.model_fields_set:
            raise ValueError("At least one course field must be provided.")
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("Course title cannot be null.")
        return self


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    title: str
    description: str | None
    sections: list[SectionResponse] = Field(default_factory=list)


class CourseListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    title: str
    description: str | None


class LessonPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=255)
    position: int | None = Field(default=None, ge=0)
    section_id: UUID | None = None

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Lesson title cannot be empty.")
        return cleaned

    @model_validator(mode="after")
    def require_patch_value(self):
        if not self.model_fields_set:
            raise ValueError("At least one lesson field must be provided.")
        if any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("Lesson fields cannot be null.")
        return self


class UploadManifestItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section_id: UUID
    title: str = Field(min_length=1, max_length=255)
    position: int = Field(ge=0)

    @field_validator("title")
    @classmethod
    def strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Lesson title cannot be empty.")
        return cleaned


class UploadManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lessons: list[UploadManifestItem] = Field(min_length=1, max_length=50)


class IngestionJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: UUID
    lesson_id: UUID
    status: Literal["queued", "processing", "succeeded", "failed"]
    progress_percent: int = Field(ge=0, le=100)
    attempts: int = Field(ge=0)
    max_attempts: int = Field(gt=0)
    error_message: str | None
    updated_at: datetime


class UploadBatchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    jobs: list[IngestionJobResponse]
    reused: int = Field(ge=0)


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "query": "How does the cell membrane regulate transport?",
                    "lesson_id": None,
                    "conversation_id": None,
                }
            ]
        },
    )

    query: str = Field(min_length=1, max_length=8_000)
    conversation_id: UUID | None = None
    lesson_id: UUID | None = None

    @field_validator("query")
    @classmethod
    def strip_query(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        if any(
            (ord(character) < 32 and character not in "\n\r\t")
            or ord(character) == 127
            for character in cleaned
        ):
            raise ValueError("Question contains unsupported control characters.")
        return cleaned


class ChatResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: UUID
    answer: GroundedAnswer


class ConversationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    course_id: UUID
    created_at: datetime
    updated_at: datetime


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: UUID
    sequence_number: int = Field(ge=0)
    role: Literal["user", "assistant"]
    content: str
    answer: GroundedAnswer | None = None
    created_at: datetime


class APIErrorPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    message: str
    details: list[dict[str, Any]] = Field(default_factory=list)


class APIErrorResponse(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "error": {
                        "code": "authentication_required",
                        "message": "A valid bearer token is required.",
                        "details": [],
                    }
                }
            ]
        },
    )

    error: APIErrorPayload


COMMON_API_RESPONSES = {
    401: {
        "model": APIErrorResponse,
        "description": "Authentication is required.",
    },
    404: {
        "model": APIErrorResponse,
        "description": "The requested resource was not found or is not owned.",
    },
    409: {
        "model": APIErrorResponse,
        "description": "The operation conflicts with existing data or job state.",
    },
    429: {
        "model": APIErrorResponse,
        "description": "The authenticated request rate limit was exceeded.",
    },
    422: {
        "model": APIErrorResponse,
        "description": "Request validation failed.",
    },
}
