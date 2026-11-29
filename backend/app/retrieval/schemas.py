from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class RetrievedChunk(BaseModel):
    """Represents a transcript chunk retrieved from vector search."""

    model_config = ConfigDict(frozen=True)

    chunk_id: UUID

    course_id: UUID
    course_title: str

    section_id: UUID
    section_title: str

    lesson_id: UUID
    lesson_title: str

    content: str

    start_ms: int
    end_ms: int

    token_count: int

    source_cue_sequences: list[int]

    chunk_metadata: dict[str, Any]

    distance: float | None = None

    similarity: float | None = Field(
        default=None,
        ge=-1.000001,
        le=1.000001,
    )

    dense_rank: int | None = Field(default=None, ge=1)
    lexical_rank: int | None = Field(default=None, ge=1)
    lexical_score: float | None = None
    fusion_score: float | None = None
    reranker_score: float | None = None
