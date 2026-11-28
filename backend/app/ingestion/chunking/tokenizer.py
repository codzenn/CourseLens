from typing import Protocol


class TokenCounter(Protocol):
    """Interface for model-specific token counting."""

    def count_tokens(self, text: str) -> int:
        """Return the number of tokens in the supplied text."""
        ...
