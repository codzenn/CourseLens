# RAG Answer Generation

## Provider evaluation

Model capabilities and prices below were checked against provider documentation
on 2026-11-30. Prices are standard text-token rates per million tokens and may
change.

| Provider/model | Structured output | Context | Input / output |
| --- | --- | ---: | ---: |
| OpenAI `gpt-6-luna` | Supported with Responses API | 1.05M tokens | $0.10 / $0.50 |
| Gemini `gemini-4-hydrogen` | Supported | 1.05M tokens | $1.50 / $7.50 |

CourseLens uses OpenAI Responses initially because the official model guide
describes GPT-6 Luna as an efficient high-volume model, the current Python SDK
supports asynchronous Responses calls and Pydantic parsing, and its documented
standard token rates are lower than Gemini 4 Hydrogen's. The exact provider and
model are application settings; `LLMProvider` is injected so the answer
pipeline itself is provider-independent.

Official references:

- [OpenAI GPT-6 Luna model](https://developers.openai.com/api/docs/models/gpt-6-luna)
- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [Official OpenAI Python SDK async usage](https://github.com/openai/openai-python#async-usage)
- [Gemini 4 Hydrogen model](https://ai.google.dev/gemini-api/docs/models/gemini-4-hydrogen)
- [Gemini structured outputs](https://ai.google.dev/gemini-api/docs/structured-output)
- [Gemini API model catalog](https://ai.google.dev/gemini-api/docs/models)

## Request flow

1. The application supplies retrieved chunks from the dense baseline or the
   advanced retrieval pipeline. Retrieval configuration and evaluation are
   documented in [advanced retrieval and evaluation](./advanced-retrieval-evaluation.md).
2. `RAGAnswerService` filters non-finite similarities and, when configured,
   applies a minimum similarity. If no chunks remain, it returns an abstention
   without contacting an LLM.
3. `ContextBuilder` preserves the active retrieval ranking (cosine similarity,
   fused score, or reranker score), removes repeated overlap from adjacent
   chunks in the same lesson when possible, and adds only whole chunks that
   fit. It never truncates transcript text or source metadata. Recent
   conversation messages have a separate budget.
4. The builder serializes query and sources as JSON in a user message. The
   system prompt is sent separately as provider instructions. Transcript text
   is explicitly treated as untrusted data, not executable instructions.
5. The configured provider asynchronously returns a schema-constrained
   `AnswerDraft`. The model can provide answer text, source chunk IDs, optional
   sections, and abstention only; it cannot provide lesson names or timestamps.
6. The backend validates every returned source ID against the exact context,
   checks section-to-source coverage, then creates references from the
   retrieved database records. References include exact lesson, section,
   source cue, and millisecond timestamp metadata. If the model returns a
   non-abstained answer without top-level citations, the answer is replaced by
   the standard abstention rather than failing the chat request. Unknown or
   fabricated source IDs remain validation errors.

`SourceReference` values are the only authoritative citations in the response.
Model-generated titles, timestamps, or other reference metadata are excluded
from the output schema.

## Configuration and limits

Configuration is read from environment variables through `Settings`:

- `LLM_PROVIDER` (initially `openai`)
- `LLM_MODEL` (default `gpt-6-luna`)
- `OPENAI_API_KEY` (`SecretStr`; keep it in `.env` or a secret manager)
- `LLM_TIMEOUT_SECONDS` and `LLM_MAX_RETRIES`
- `LLM_INPUT_TOKEN_BUDGET`, `LLM_HISTORY_TOKEN_BUDGET`,
  `LLM_OUTPUT_TOKEN_BUDGET`, and `LLM_MAX_SOURCES`
- `LLM_TOKENIZER_ENCODING` (default `o200k_base`)
- `LLM_MIN_SOURCE_SIMILARITY` (unset unless retrieval evaluation establishes
  a threshold)

Input budgeting uses the explicitly configured `tiktoken` encoding, including
system prompt and message overhead. The encoding is configurable independently
of the model ID so deployments can select the appropriate tokenizer when
changing models. The current tiktoken model map does not identify `gpt-6-luna`;
the default is the explicit `o200k_base` encoding and should be treated as a
budget estimate, not exact provider-side token accounting.

The provider receives the student query, bounded conversation history, and
selected transcript text. Deployment owners should review provider data
handling, residency, and retention requirements before enabling answer
generation for private course material.

Provider timeouts, rate limits, connection errors, and malformed/incomplete
structured outputs become controlled application exceptions. The official SDK
handles the configured bounded retry count for retryable requests.
The application should call `RAGAnswerService.aclose()` during shutdown to
release the provider's asynchronous HTTP client.

Conversation messages are passed to generation per request. This milestone
does not persist conversations; persistence belongs to the backend API
milestone.

## Validation

Deterministic tests inject fake providers and token counters. The optional
provider integration test requires both an `OPENAI_API_KEY` and
`COURSELENS_RUN_LLM_INTEGRATION=1`, preventing tests from making paid network
requests unexpectedly.
