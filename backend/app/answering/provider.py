from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel, ConfigDict, Field


class LLMMessage(BaseModel):
    """A conversation message passed to a provider."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    role: Literal["user", "assistant"]
    content: str


class GenerationRequest(BaseModel):
    """Provider-independent structured generation input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    system_prompt: str
    messages: list[LLMMessage]
    max_output_tokens: int = Field(gt=0)


OutputModel = TypeVar("OutputModel", bound=BaseModel)


class ProviderTokenUsage(BaseModel):
    """Token counts returned by a provider when available."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class GenerationResult[OutputModel: BaseModel](BaseModel):
    """Structured output plus optional provider-reported usage."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    output: OutputModel
    usage: ProviderTokenUsage | None = None


class LLMProvider(Protocol):
    """Async provider interface for schema-constrained text generation."""

    async def generate(
        self,
        request: GenerationRequest,
        response_model: type[OutputModel],
    ) -> OutputModel | GenerationResult[OutputModel]:
        """Return a parsed model matching the supplied response schema."""
        ...

    async def aclose(self) -> None:
        """Release provider network resources."""
        ...
