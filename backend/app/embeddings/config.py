from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import EMBEDDING_DIMENSION


class EmbeddingConfig(BaseModel):
    """Configuration for the CourseLens embedding model."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    model_name: str = "Qwen/Qwen3-Embedding-0.6B"

    embedding_dimension: Literal[1024] = EMBEDDING_DIMENSION

    device: Literal["auto", "mps", "cpu", "cuda"] = "auto"

    batch_size: int = Field(
        default=16,
        gt=0,
    )

    normalize_embeddings: Literal[True] = True
