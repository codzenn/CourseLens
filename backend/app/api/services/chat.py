from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.answering.models import ConversationMessage, GroundedAnswer
from app.answering.service import RAGAnswerService
from app.api.errors import APIError
from app.api.schemas import ChatRequest
from app.api.services.courses import CourseApplicationService
from app.models import ChatMessage, Conversation, Course
from app.retrieval.advanced import AdvancedRetrievalService


class ChatApplicationService:
    """Coordinates owned conversation history, RAG, and message persistence."""

    def __init__(
        self,
        retrieval_service: AdvancedRetrievalService | None = None,
        answer_service: RAGAnswerService | None = None,
    ) -> None:
        self.retrieval_service = retrieval_service
        self.answer_service = answer_service
        self.course_service = CourseApplicationService()

    async def ask(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        request: ChatRequest,
    ) -> tuple[UUID, GroundedAnswer]:
        if self.retrieval_service is None or self.answer_service is None:
            raise RuntimeError("RAG services are required to ask a course question.")
        course_result = await session.execute(
            select(Course.id).where(
                Course.id == course_id,
                Course.owner_id == owner_id,
            )
        )
        if course_result.scalar_one_or_none() is None:
            raise APIError(404, "course_not_found", "Course was not found.")
        history: list[ConversationMessage] = []
        conversation: Conversation | None = None
        if request.conversation_id is not None:
            conversation = await self._owned_conversation(
                session,
                owner_id,
                course_id,
                request.conversation_id,
            )
            result = await session.execute(
                select(ChatMessage)
                .where(ChatMessage.conversation_id == conversation.id)
                .order_by(
                    ChatMessage.sequence_number.desc(),
                    ChatMessage.id.desc(),
                )
                .limit(100)
            )
            history = [
                ConversationMessage(role=message.role, content=message.content)
                for message in reversed(result.scalars().all())
            ]

        if request.lesson_id is not None:
            await self.course_service.owned_lesson(
                session,
                owner_id,
                course_id,
                request.lesson_id,
            )

        result = await self.retrieval_service.answer(
            session,
            course_id,
            request.query,
            self.answer_service,
            lesson_id=request.lesson_id,
            conversation_history=history,
            after_retrieval=session.commit,
        )

        conversation_id = conversation.id if conversation is not None else uuid4()
        async with session.begin():
            if conversation is None:
                conversation = Conversation(
                    id=conversation_id,
                    owner_id=owner_id,
                    course_id=course_id,
                )
                session.add(conversation)
                await session.flush()
                next_sequence = 0
            else:
                locked_result = await session.execute(
                    select(Conversation)
                    .where(
                        Conversation.id == conversation_id,
                        Conversation.owner_id == owner_id,
                        Conversation.course_id == course_id,
                    )
                    .with_for_update()
                )
                conversation = locked_result.scalar_one_or_none()
                if conversation is None:
                    raise APIError(
                        404,
                        "conversation_not_found",
                        "Conversation was not found for this course.",
                    )
                conversation.updated_at = datetime.now(UTC)
                max_sequence_result = await session.execute(
                    select(func.max(ChatMessage.sequence_number)).where(
                        ChatMessage.conversation_id == conversation_id
                    )
                )
                max_sequence = max_sequence_result.scalar_one_or_none()
                next_sequence = 0 if max_sequence is None else max_sequence + 1
            session.add_all(
                [
                    ChatMessage(
                        conversation_id=conversation_id,
                        sequence_number=next_sequence,
                        role="user",
                        content=request.query.strip(),
                    ),
                    ChatMessage(
                        conversation_id=conversation_id,
                        sequence_number=next_sequence + 1,
                        role="assistant",
                        content=result.answer.answer,
                        answer_payload=result.answer.model_dump(mode="json"),
                    ),
                ]
            )
        return conversation_id, result.answer

    async def get_conversation(
        self,
        session: AsyncSession,
        owner_id: UUID,
        conversation_id: UUID,
    ) -> Conversation:
        result = await session.execute(
            select(Conversation)
            .join(Course, Course.id == Conversation.course_id)
            .where(
                Conversation.id == conversation_id,
                Conversation.owner_id == owner_id,
                Course.owner_id == owner_id,
            )
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise APIError(
                404,
                "conversation_not_found",
                "Conversation was not found.",
            )
        return conversation

    async def list_messages(
        self,
        session: AsyncSession,
        owner_id: UUID,
        conversation_id: UUID,
        *,
        offset: int = 0,
        limit: int = 100,
    ) -> tuple[Conversation, list[ChatMessage]]:
        conversation = await self.get_conversation(
            session,
            owner_id,
            conversation_id,
        )
        result = await session.execute(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation.id)
            .order_by(ChatMessage.sequence_number, ChatMessage.id)
            .offset(offset)
            .limit(limit)
        )
        return conversation, list(result.scalars().all())

    async def _owned_conversation(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        conversation_id: UUID,
    ) -> Conversation:
        result = await session.execute(
            select(Conversation)
            .join(Course, Course.id == Conversation.course_id)
            .where(
                Conversation.id == conversation_id,
                Conversation.course_id == course_id,
                Conversation.owner_id == owner_id,
                Course.owner_id == owner_id,
            )
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise APIError(
                404,
                "conversation_not_found",
                "Conversation was not found for this course.",
            )
        return conversation
