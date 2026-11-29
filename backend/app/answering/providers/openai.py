from __future__ import annotations

from typing import TYPE_CHECKING, TypeVar

from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AsyncOpenAI,
    RateLimitError,
)
from pydantic import BaseModel, SecretStr, ValidationError

from app.answering.errors import (
    LLMConfigurationError,
    LLMProviderError,
    LLMRateLimitError,
    LLMStructuredOutputError,
    LLMTimeoutError,
)
from app.answering.provider import (
    GenerationRequest,
    GenerationResult,
    LLMProvider,
    ProviderTokenUsage,
)

if TYPE_CHECKING:
    from app.core.config import Settings

OutputModel = TypeVar("OutputModel", bound=BaseModel)


class OpenAIResponsesProvider(LLMProvider):
    """OpenAI Responses API adapter using asynchronous structured parsing."""

    def __init__(
        self,
        api_key: SecretStr | None,
        model: str,
        timeout_seconds: float = 30.0,
        max_retries: int = 2,
        client: AsyncOpenAI | None = None,
    ) -> None:
        if client is None and (
            api_key is None or not api_key.get_secret_value().strip()
        ):
            raise LLMConfigurationError(
                "OPENAI_API_KEY must be configured to use the OpenAI provider."
            )

        self.model = model
        self.client = client or AsyncOpenAI(
            api_key=api_key.get_secret_value(),
            timeout=timeout_seconds,
            max_retries=max_retries,
        )

    async def generate(
        self,
        request: GenerationRequest,
        response_model: type[OutputModel],
    ) -> GenerationResult[OutputModel]:
        input_messages = [
            {"role": message.role, "content": message.content}
            for message in request.messages
        ]

        try:
            response = await self.client.responses.parse(
                model=self.model,
                input=input_messages,
                instructions=request.system_prompt,
                text_format=response_model,
                max_output_tokens=request.max_output_tokens,
            )
        except APITimeoutError as exc:
            raise LLMTimeoutError("OpenAI generation timed out.") from exc
        except RateLimitError as exc:
            raise LLMRateLimitError("OpenAI rate limit was reached.") from exc
        except APIConnectionError as exc:
            raise LLMProviderError("Unable to connect to OpenAI.") from exc
        except APIError as exc:
            raise LLMProviderError("OpenAI generation failed.") from exc
        except ValidationError as exc:
            raise LLMStructuredOutputError(
                "OpenAI returned structured output that failed schema validation."
            ) from exc

        if response.status != "completed":
            raise LLMStructuredOutputError(
                f"OpenAI response did not complete (status: {response.status})."
            )

        if response.output_parsed is None:
            raise LLMStructuredOutputError(
                "OpenAI returned no parsed response; the response may be a refusal."
            )

        try:
            parsed_output = response_model.model_validate(response.output_parsed)
        except ValidationError as exc:
            raise LLMStructuredOutputError(
                "OpenAI response did not match the requested schema."
            ) from exc
        raw_usage = getattr(response, "usage", None)
        usage = (
            ProviderTokenUsage(
                input_tokens=raw_usage.input_tokens,
                output_tokens=raw_usage.output_tokens,
            )
            if raw_usage is not None
            else None
        )
        return GenerationResult[response_model](
            output=parsed_output,
            usage=usage,
        )

    async def aclose(self) -> None:
        await self.client.close()


def create_openai_provider(settings: Settings) -> OpenAIResponsesProvider:
    return OpenAIResponsesProvider(
        api_key=settings.openai_api_key,
        model=settings.llm_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )
