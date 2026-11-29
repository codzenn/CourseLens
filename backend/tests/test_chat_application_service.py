import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

from app.answering.models import GroundedAnswer
from app.api.schemas import ChatRequest
from app.api.services.chat import ChatApplicationService
from app.models import ChatMessage, Conversation


class FakeResult:
    def __init__(self, value):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalars(self):
        return self

    def all(self):
        return self.value


class FakeSession:
    def __init__(self, course_id):
        self.course_id = course_id
        self.added_messages = []
        self.added_objects = []
        self.commits = 0

    async def execute(self, _statement):
        return FakeResult(self.course_id)

    async def commit(self):
        self.commits += 1

    async def flush(self):
        return None

    @asynccontextmanager
    async def begin(self):
        yield self

    def add_all(self, messages):
        self.added_messages.extend(messages)

    def add(self, value):
        self.added_objects.append(value)


class FakeRetrievalService:
    def __init__(self, answer):
        self.answer_value = answer

    async def answer(
        self,
        _session,
        _course_id,
        _query,
        _answer_service,
        *,
        after_retrieval,
        **kwargs,
    ):
        self.history = kwargs.get("conversation_history")
        await after_retrieval()
        return type("AnswerResult", (), {"answer": self.answer_value})()


def test_chat_persists_user_and_grounded_assistant_turn_after_retrieval():
    owner_id = uuid4()
    course_id = uuid4()
    session = FakeSession(course_id)
    answer = GroundedAnswer(
        answer="The transcript does not contain enough evidence.",
        sources=[],
        sections=[],
        abstained=True,
    )
    service = ChatApplicationService(
        FakeRetrievalService(answer),
        answer_service=object(),
    )

    conversation_id, result = asyncio.run(
        service.ask(
            session,
            owner_id,
            course_id,
            ChatRequest(query="Explain this lesson."),
        )
    )

    assert conversation_id is not None
    assert result == answer
    assert session.commits == 1
    assert [message.role for message in session.added_messages] == [
        "user",
        "assistant",
    ]
    assert [message.sequence_number for message in session.added_messages] == [0, 1]
    assert session.added_messages[-1].answer_payload["abstained"] is True


def test_follow_up_uses_saved_history_and_continues_message_sequence():
    owner_id = uuid4()
    course_id = uuid4()
    conversation_id = uuid4()
    conversation = Conversation(
        id=conversation_id,
        owner_id=owner_id,
        course_id=course_id,
    )
    prior_messages = [
        ChatMessage(
            id=uuid4(),
            conversation_id=conversation_id,
            sequence_number=1,
            role="assistant",
            content="The transcript describes transport.",
        ),
        ChatMessage(
            id=uuid4(),
            conversation_id=conversation_id,
            sequence_number=0,
            role="user",
            content="Explain membrane transport.",
        ),
    ]

    class SequencedSession(FakeSession):
        def __init__(self):
            super().__init__(course_id)
            self.results = [
                FakeResult(course_id),
                FakeResult(conversation),
                FakeResult(prior_messages),
                FakeResult(conversation),
                FakeResult(1),
            ]

        async def execute(self, _statement):
            return self.results.pop(0)

    session = SequencedSession()
    answer = GroundedAnswer(
        answer="The course transcript does not clarify that point.",
        sources=[],
        sections=[],
        abstained=True,
    )
    retrieval = FakeRetrievalService(answer)
    service = ChatApplicationService(retrieval, answer_service=object())

    _, result = asyncio.run(
        service.ask(
            session,
            owner_id,
            course_id,
            ChatRequest(
                query="What about that?",
                conversation_id=conversation_id,
            ),
        )
    )

    assert result == answer
    assert [message.content for message in retrieval.history] == [
        "Explain membrane transport.",
        "The transcript describes transport.",
    ]
    assert [message.sequence_number for message in session.added_messages] == [2, 3]
