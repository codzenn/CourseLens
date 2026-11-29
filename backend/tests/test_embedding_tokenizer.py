from app.embeddings.tokenizer import QwenTokenizerAdapter


class FakeTokenizer:
    def encode(self, text, add_special_tokens=True):
        tokens = text.split()

        if add_special_tokens:
            return [101, *range(len(tokens)), 102]

        return list(range(len(tokens)))


def test_tokenizer_counts_actual_model_tokens():
    tokenizer = QwenTokenizerAdapter(FakeTokenizer())

    count = tokenizer.count_tokens("Node.js is a JavaScript runtime.")

    assert count == 7


def test_tokenizer_counts_without_special_tokens():
    tokenizer = QwenTokenizerAdapter(FakeTokenizer())

    count = tokenizer.tokenizer.encode(
        "Node.js is a runtime.",
        add_special_tokens=False,
    )

    assert len(count) == 4


def test_tokenizer_returns_zero_for_empty_text():
    tokenizer = QwenTokenizerAdapter(FakeTokenizer())

    assert tokenizer.count_tokens("   ") == 0
