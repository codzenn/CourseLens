import asyncio
import os
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.answering.models import GroundedAnswer
from app.api.errors import APIError
from app.api.oidc import resolve_user_id
from app.api.rate_limit import enforce_rate_limit
from app.api.schemas import ChatRequest, UploadManifestItem
from app.api.services.chat import ChatApplicationService
from app.api.services.courses import CourseApplicationService
from app.api.services.uploads import (
    SubtitleUpload,
    SubtitleUploadApplicationService,
    requeue_stale_ingestion_jobs,
)
from app.models import ChatMessage, Course, Lesson, Section

DATABASE_URL = os.getenv("COURSELENS_TEST_DATABASE_URL")


class AbstainingRetrievalService:
    async def answer(
        self,
        _session,
        _course_id,
        _query,
        _answer_service,
        *,
        after_retrieval,
        **_kwargs,
    ):
        await after_retrieval()
        return SimpleNamespace(
            answer=GroundedAnswer(
                answer="Not enough course evidence.",
                sources=[],
                sections=[],
                abstained=True,
            )
        )


@pytest.mark.skipif(
    not DATABASE_URL,
    reason="Set COURSELENS_TEST_DATABASE_URL to an isolated migrated PostgreSQL database",
)
def test_postgresql_api_ownership_upload_deduplication_chat_and_rollback():
    async def run_test():
        engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
        try:
            async with engine.connect() as connection:
                outer_transaction = await connection.begin()
                session = AsyncSession(
                    bind=connection,
                    expire_on_commit=False,
                    join_transaction_mode="create_savepoint",
                )
                course_ids = []
                try:
                    postgres_version, pgvector_version = (
                        await session.execute(
                            text(
                                "SELECT current_setting('server_version_num')::int, "
                                "(SELECT extversion FROM pg_extension "
                                "WHERE extname = 'vector')"
                            )
                        )
                    ).one()
                    assert postgres_version // 10000 == 17
                    assert pgvector_version == "0.8.7"

                    await session.commit()
                    owner_a = (
                        await resolve_user_id(
                            session,
                            "https://identity.example/",
                            f"student-{uuid4()}",
                        )
                    ).id
                    owner_b = (
                        await resolve_user_id(
                            session,
                            "https://identity.example/",
                            f"student-{uuid4()}",
                        )
                    ).id
                    stable_user_a = await resolve_user_id(
                        session,
                        "https://identity.example/",
                        "stable-subject",
                    )
                    stable_user_b = await resolve_user_id(
                        session,
                        "https://identity.example/",
                        "stable-subject",
                    )
                    assert stable_user_a.id == stable_user_b.id
                    await enforce_rate_limit(session, owner_a, "test", 2)
                    await enforce_rate_limit(session, owner_a, "test", 2)
                    with pytest.raises(APIError) as rate_limited:
                        await enforce_rate_limit(session, owner_a, "test", 2)
                    assert rate_limited.value.status_code == 429
                    course_a = Course(
                        owner_id=owner_a,
                        title="API isolation A",
                        sections=[Section(title="Section A", position=0)],
                    )
                    course_b = Course(
                        owner_id=owner_b,
                        title="API isolation B",
                        sections=[Section(title="Section B", position=0)],
                    )
                    session.add_all([course_a, course_b])
                    await session.flush()
                    course_ids = [course_a.id, course_b.id]
                    section_a = course_a.sections[0]

                    courses = CourseApplicationService()
                    assert (
                        await courses.get_course(session, owner_a, course_a.id)
                    ).id == course_a.id
                    with pytest.raises(APIError) as not_owned:
                        await courses.get_course(session, owner_a, course_b.id)
                    assert not_owned.value.status_code == 404
                    await session.commit()

                    upload = SubtitleUpload(
                        filename="lesson.vtt",
                        content="WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nText\n",
                        content_sha256="a" * 64,
                        source_format="vtt",
                        manifest=UploadManifestItem(
                            section_id=section_a.id,
                            title="Lesson",
                            position=0,
                        ),
                    )
                    upload_service = SubtitleUploadApplicationService()
                    first_jobs, _, first_reused = await upload_service.create_jobs(
                        session,
                        owner_a,
                        course_a.id,
                        [upload],
                    )
                    second_jobs, _, second_reused = await upload_service.create_jobs(
                        session,
                        owner_a,
                        course_a.id,
                        [upload],
                    )
                    assert first_reused == 0
                    assert second_reused == 1
                    assert first_jobs[0].id == second_jobs[0].id
                    first_jobs[0].status = "processing"
                    first_jobs[0].updated_at = datetime.now(UTC) - timedelta(minutes=31)
                    await session.commit()
                    assert await requeue_stale_ingestion_jobs(session) == 1
                    await session.refresh(first_jobs[0])
                    assert first_jobs[0].status == "queued"

                    chat_service = ChatApplicationService(
                        retrieval_service=AbstainingRetrievalService(),
                        answer_service=object(),
                    )
                    conversation_id, answer = await chat_service.ask(
                        session,
                        owner_a,
                        course_a.id,
                        ChatRequest(query="What does this lesson explain?"),
                    )
                    assert answer.abstained
                    conversation, messages = await chat_service.list_messages(
                        session,
                        owner_a,
                        conversation_id,
                    )
                    assert conversation.course_id == course_a.id
                    assert [message.role for message in messages] == [
                        "user",
                        "assistant",
                    ]
                    assert messages[-1].answer_payload["abstained"] is True
                    with pytest.raises(APIError):
                        await chat_service.get_conversation(
                            session,
                            owner_b,
                            conversation_id,
                        )

                    lesson_count = await session.scalar(
                        select(Lesson.id).where(Lesson.section_id == section_a.id)
                    )
                    assert lesson_count is not None
                    message_count = await session.scalar(
                        select(ChatMessage.id).where(
                            ChatMessage.conversation_id == conversation_id
                        )
                    )
                    assert message_count is not None
                finally:
                    await session.close()
                    await outer_transaction.rollback()

                if course_ids:
                    remaining_courses = (
                        (
                            await connection.execute(
                                select(Course.id).where(Course.id.in_(course_ids))
                            )
                        )
                        .scalars()
                        .all()
                    )
                    assert remaining_courses == []
                    await connection.rollback()
        finally:
            await engine.dispose()

    asyncio.run(run_test())
