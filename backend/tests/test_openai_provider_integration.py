import asyncio
import os

import pytest
from pydantic import SecretStr

from app.answering.models import AnswerDraft
from app.answering.provider import GenerationRequest, LLMMessage
from app.answering.providers.openai import OpenAIResponsesProvider

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
MODEL = os.getenv("LLM_MODEL", "gpt-6-luna")


@pytest.mark.skipif(
    os.getenv("COURSELENS_RUN_LLM_INTEGRATION") != "1" or not OPENAI_API_KEY,
    reason=(
        "Set COURSELENS_RUN_LLM_INTEGRATION=1 and configure OPENAI_API_KEY "
        "to run the provider integration test"
    ),
)
def test_openai_structured_response_integration():
    async def run_test():
        if not OPENAI_API_KEY:
            pytest.skip("OPENAI_API_KEY is not configured.")
        provider = OpenAIResponsesProvider(
            api_key=SecretStr(OPENAI_API_KEY),
            model=MODEL,
        )
        try:
            result = await provider.generate(
                GenerationRequest(
                    system_prompt=(
                        "Return a structured abstention. Do not invent evidence."
                    ),
                    messages=[
                        LLMMessage(
                            role="user",
                            content="No course source was provided.",
                        )
                    ],
                    max_output_tokens=150,
                ),
                AnswerDraft,
            )
            assert isinstance(result, AnswerDraft)
            assert isinstance(result.abstained, bool)
        finally:
            await provider.aclose()

    asyncio.run(run_test())
