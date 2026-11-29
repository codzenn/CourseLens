from typing import Protocol

import tiktoken


class TokenCounter(Protocol):
    def count_tokens(self, text: str) -> int:
        """Count input tokens for the configured provider tokenizer."""
        ...


class TiktokenTokenCounter:
    """Counts tokens with an explicitly configured tiktoken encoding."""

    def __init__(self, encoding_name: str = "o200k_base") -> None:
        self.encoding = tiktoken.get_encoding(encoding_name)

    def count_tokens(self, text: str) -> int:
        if not isinstance(text, str):
            raise TypeError("Tokenization input must be a string.")
        return len(self.encoding.encode(text, disallowed_special=()))
