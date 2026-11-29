from typing import Any


class QwenTokenizerAdapter:
    """Adapts the Qwen tokenizer to CourseLens TokenCounter interface."""

    def __init__(self, tokenizer: Any) -> None:
        self.tokenizer = tokenizer

    def count_tokens(self, text: str) -> int:
        """Count tokens using the actual Qwen tokenizer."""

        if not isinstance(text, str):
            raise TypeError("Tokenization input must be a string.")

        if not text.strip():
            return 0

        token_ids = self.tokenizer.encode(
            text,
            add_special_tokens=True,
        )

        return len(token_ids)
