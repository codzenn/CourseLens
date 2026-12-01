import pytest
from pydantic import ValidationError

from app.api.schemas import ChatRequest


@pytest.mark.parametrize(
    "query",
    ["", "  ", "Question\x00with control character", "Q" * 8_001],
)
def test_chat_query_rejects_empty_control_characters_and_oversized_input(query):
    with pytest.raises(ValidationError):
        ChatRequest(query=query)
