class AnswerGenerationError(RuntimeError):
    """Base error for grounded answer generation."""


class LLMConfigurationError(AnswerGenerationError):
    """Raised when the selected language model provider is misconfigured."""


class LLMProviderError(AnswerGenerationError):
    """Raised when a language model provider request fails."""


class LLMTimeoutError(LLMProviderError):
    """Raised when generation exceeds the configured timeout."""


class LLMRateLimitError(LLMProviderError):
    """Raised when the provider rate limit is reached."""


class LLMStructuredOutputError(LLMProviderError):
    """Raised when the provider cannot return the requested structured output."""


class ContextBudgetError(AnswerGenerationError):
    """Raised when the query cannot fit within the available input budget."""


class AnswerValidationError(AnswerGenerationError):
    """Raised when a generated answer violates CourseLens grounding rules."""


class InvalidCitationError(AnswerValidationError):
    """Raised when a generated citation does not map to retrieved evidence."""
