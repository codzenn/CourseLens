
from pydantic import BaseModel, ConfigDict, Field


class RetrievalConfig(BaseModel):
    """Configuration for transcript retrieval."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    top_k: int = Field(
        default=5,
        ge=1,
        le=100,
    )

    # Keep this disabled until retrieval evaluation
    # establishes a suitable threshold.
    min_similarity: float | None = Field(
        default=None,
        ge=-1.0,
        le=1.0,
    )
