import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class RetrievalTraceChunk(BaseModel):
    """Rank and score details for one chunk in a retrieval trace."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    chunk_id: UUID
    dense_rank: int | None = None
    dense_similarity: float | None = None
    lexical_rank: int | None = None
    lexical_score: float | None = None
    fusion_score: float | None = None
    reranker_score: float | None = None


class RetrievalTraceRecord(BaseModel):
    """One bounded trace for a retrieval-and-answer operation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_id: UUID = Field(default_factory=uuid4)
    course_id: UUID
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    original_query: str | None = None
    rewritten_queries: list[str] = Field(default_factory=list)
    retrieved_chunks: list[RetrievalTraceChunk] = Field(default_factory=list)
    query_transformation_latency_ms: float = Field(default=0, ge=0)
    retrieval_latency_ms: float = Field(ge=0)
    reranking_latency_ms: float = Field(default=0, ge=0)
    context: str | None = None
    generation_latency_ms: float | None = Field(default=None, ge=0)
    query_input_tokens: int | None = Field(default=None, ge=0)
    query_output_tokens: int | None = Field(default=None, ge=0)
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    token_counts_estimated: bool = True
    abstained: bool | None = None
    status: str = "completed"
    error_type: str | None = None


class TraceSink(Protocol):
    """Replaceable destination for opt-in RAG traces."""

    async def emit(self, record: RetrievalTraceRecord) -> None:
        """Persist a trace record."""
        ...


class JsonlTraceSink:
    """Appends local JSONL traces with content redacted unless explicitly enabled."""

    def __init__(self, path: str | Path, *, include_content: bool = False) -> None:
        self.path = Path(path)
        self.include_content = include_content
        self._write_lock = asyncio.Lock()

    async def emit(self, record: RetrievalTraceRecord) -> None:
        safe_record = record
        if not self.include_content:
            safe_record = record.model_copy(
                update={
                    "original_query": None,
                    "rewritten_queries": [],
                    "context": None,
                }
            )
        line = json.dumps(
            safe_record.model_dump(mode="json"),
            ensure_ascii=False,
            separators=(",", ":"),
        )
        async with self._write_lock:
            await asyncio.to_thread(self._append_line, line)

    def _append_line(self, line: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.touch(mode=0o600, exist_ok=True)
        self.path.chmod(0o600)
        descriptor = os.open(
            self.path,
            os.O_APPEND | os.O_WRONLY,
        )
        with os.fdopen(descriptor, "a", encoding="utf-8") as trace_file:
            trace_file.write(f"{line}\n")
