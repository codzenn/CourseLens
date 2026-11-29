import asyncio
import json
import stat
from uuid import uuid4

from app.observability.traces import (
    JsonlTraceSink,
    RetrievalTraceChunk,
    RetrievalTraceRecord,
)


def build_trace():
    chunk_id = uuid4()
    return RetrievalTraceRecord(
        course_id=uuid4(),
        original_query="private student question",
        rewritten_queries=["private rewritten question"],
        retrieved_chunks=[
            RetrievalTraceChunk(
                chunk_id=chunk_id,
                dense_rank=1,
                dense_similarity=0.87,
                lexical_rank=2,
                lexical_score=1.2,
                fusion_score=0.04,
                reranker_score=3.1,
            )
        ],
        retrieval_latency_ms=12.5,
        reranking_latency_ms=2.5,
        context='{"transcript_text":"private lesson text"}',
        generation_latency_ms=25.0,
        input_tokens=100,
        output_tokens=20,
        token_counts_estimated=False,
        abstained=False,
    )


def test_local_trace_redacts_query_and_transcript_content_by_default(tmp_path):
    trace_path = tmp_path / "traces.jsonl"

    asyncio.run(JsonlTraceSink(trace_path).emit(build_trace()))

    payload = json.loads(trace_path.read_text(encoding="utf-8"))
    assert payload["original_query"] is None
    assert payload["rewritten_queries"] == []
    assert payload["context"] is None
    assert payload["retrieved_chunks"][0]["reranker_score"] == 3.1
    assert payload["input_tokens"] == 100
    assert payload["abstained"] is False
    assert "private" not in trace_path.read_text(encoding="utf-8")
    assert stat.S_IMODE(trace_path.stat().st_mode) == 0o600


def test_trace_content_is_written_only_with_explicit_opt_in(tmp_path):
    trace_path = tmp_path / "private" / "traces.jsonl"

    asyncio.run(JsonlTraceSink(trace_path, include_content=True).emit(build_trace()))

    payload = json.loads(trace_path.read_text(encoding="utf-8"))
    assert payload["original_query"] == "private student question"
    assert payload["rewritten_queries"] == ["private rewritten question"]
    assert "private lesson text" in payload["context"]
