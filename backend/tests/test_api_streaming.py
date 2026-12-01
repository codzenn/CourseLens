import json
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient

from app.answering.models import GroundedAnswer, SourceReference
from app.api.dependencies import get_current_owner, get_db_session, get_rag_services
from app.main import app


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def one(self):
        return self.value


class FakeSession:
    def __init__(self, course_id):
        self.course_id = course_id

    async def execute(self, _statement):
        if getattr(_statement, "is_insert", False):
            return FakeResult((datetime.now(UTC), 1))
        return FakeResult(self.course_id)

    async def commit(self):
        return None

    async def flush(self):
        return None

    @asynccontextmanager
    async def begin(self):
        yield self

    def add(self, _value):
        return None

    def add_all(self, _values):
        return None


class FakeRetrievalService:
    def __init__(self, answer):
        self.answer_value = answer

    async def answer(self, _session, _course, _query, _answer_service, **kwargs):
        await kwargs["after_retrieval"]()
        return type("AnswerResult", (), {"answer": self.answer_value})()


def test_sse_emits_answer_then_verified_citations_and_done():
    owner_id = uuid4()
    course_id = uuid4()
    source = SourceReference(
        chunk_id=uuid4(),
        course_id=course_id,
        course_title="Cell Biology",
        section_id=uuid4(),
        section_title="Membranes",
        lesson_id=uuid4(),
        lesson_title="Transport",
        start_ms=12_000,
        end_ms=18_000,
        source_cue_sequences=[2, 3],
        chunk_metadata={},
    )
    grounded_answer = GroundedAnswer(
        answer="The membrane regulates movement across the cell boundary.",
        sources=[source],
        sections=[],
        abstained=False,
    )
    original_overrides = app.dependency_overrides.copy()

    async def provide_session():
        yield FakeSession(course_id)

    app.dependency_overrides[get_db_session] = provide_session
    app.dependency_overrides[get_current_owner] = lambda: owner_id
    app.dependency_overrides[get_rag_services] = lambda: (
        FakeRetrievalService(grounded_answer),
        object(),
    )
    try:
        with TestClient(app) as client:
            response = client.post(
                f"/api/v1/courses/{course_id}/chat/stream",
                json={"query": "How does transport work?"},
            )
    finally:
        app.dependency_overrides = original_overrides

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    events = response.text.strip().split("\n\n")
    assert [event.splitlines()[0] for event in events] == [
        "event: status",
        "event: answer",
        "event: citations",
        "event: done",
    ]
    citation_data = json.loads(events[2].split("data: ", 1)[1])
    assert citation_data[0]["chunk_id"] == str(source.chunk_id)
    assert citation_data[0]["start_ms"] == 12_000
