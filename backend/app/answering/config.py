from pydantic import BaseModel, ConfigDict, Field


class AnswerGenerationConfig(BaseModel):
    """Token, context, and grounding limits for answer generation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    input_token_budget: int = Field(default=12_000, ge=256)
    history_token_budget: int = Field(default=2_000, ge=0)
    output_token_budget: int = Field(default=1_200, ge=1)
    max_sources: int = Field(default=12, ge=1, le=100)
    min_source_similarity: float | None = Field(default=None, ge=-1.0, le=1.0)
