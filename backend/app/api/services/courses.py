from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.errors import APIError
from app.api.schemas import (
    CourseCreate,
    CoursePatch,
    LessonPatch,
    SectionCreate,
    SectionPatch,
)
from app.models import Course, IngestionJob, Lesson, Section


class CourseApplicationService:
    """Owns course/section transactions and enforces owner-scoped access."""

    @staticmethod
    def _course_query(owner_id: UUID):
        return (
            select(Course)
            .where(Course.owner_id == owner_id)
            .options(
                selectinload(Course.sections).selectinload(Section.lessons),
            )
        )

    async def create_course(
        self,
        session: AsyncSession,
        owner_id: UUID,
        request: CourseCreate,
    ) -> Course:
        positions = [section.position for section in request.sections]
        if len(positions) != len(set(positions)):
            raise APIError(
                422,
                "duplicate_section_position",
                "Section positions must be unique within a course.",
            )
        async with session.begin():
            course = Course(
                owner_id=owner_id,
                title=request.title.strip(),
                description=request.description,
                sections=[
                    Section(
                        title=section.title.strip(),
                        position=section.position,
                    )
                    for section in request.sections
                ],
            )
            session.add(course)
            await session.flush()
        return course

    async def list_courses(
        self,
        session: AsyncSession,
        owner_id: UUID,
        *,
        offset: int = 0,
        limit: int = 50,
    ) -> list[Course]:
        result = await session.execute(
            select(Course)
            .where(Course.owner_id == owner_id)
            .order_by(Course.created_at.desc(), Course.id)
            .offset(offset)
            .limit(limit)
        )
        return list(result.scalars().unique().all())

    async def get_course(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
    ) -> Course:
        result = await session.execute(
            self._course_query(owner_id).where(Course.id == course_id)
        )
        course = result.scalars().unique().one_or_none()
        if course is None:
            raise APIError(404, "course_not_found", "Course was not found.")
        return course

    async def update_course(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        request: CoursePatch,
    ) -> Course:
        async with session.begin():
            course = await self._owned_course(session, owner_id, course_id)
            for name in request.model_fields_set:
                value = getattr(request, name)
                setattr(course, name, value.strip() if name == "title" else value)
            await session.flush()
        return await self.get_course(session, owner_id, course_id)

    async def delete_course(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
    ) -> None:
        async with session.begin():
            course = await self._owned_course(session, owner_id, course_id)
            await session.delete(course)

    async def create_section(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        request: SectionCreate,
    ) -> Section:
        async with session.begin():
            await self._owned_course(session, owner_id, course_id)
            section = Section(
                course_id=course_id,
                title=request.title.strip(),
                position=request.position,
            )
            session.add(section)
            await session.flush()
        result = await session.execute(
            select(Section)
            .where(Section.id == section.id)
            .options(selectinload(Section.lessons))
        )
        return result.scalars().one()

    async def update_section(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        section_id: UUID,
        request: SectionPatch,
    ) -> Section:
        async with session.begin():
            section = await self._owned_section(
                session,
                owner_id,
                course_id,
                section_id,
            )
            for name in request.model_fields_set:
                value = getattr(request, name)
                setattr(section, name, value.strip() if name == "title" else value)
            await session.flush()
        result = await session.execute(
            select(Section)
            .where(Section.id == section_id)
            .options(selectinload(Section.lessons))
        )
        return result.scalars().one()

    async def delete_section(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        section_id: UUID,
    ) -> None:
        async with session.begin():
            section = await self._owned_section(
                session,
                owner_id,
                course_id,
                section_id,
            )
            await session.delete(section)

    async def update_lesson(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        lesson_id: UUID,
        request: LessonPatch,
    ) -> Lesson:
        async with session.begin():
            lesson = await self.owned_lesson(
                session,
                owner_id,
                course_id,
                lesson_id,
            )
            if "section_id" in request.model_fields_set:
                section_result = await session.execute(
                    select(Section.id)
                    .join(Course, Course.id == Section.course_id)
                    .where(
                        Section.id == request.section_id,
                        Section.course_id == course_id,
                        Course.owner_id == owner_id,
                    )
                )
                if section_result.scalar_one_or_none() is None:
                    raise APIError(
                        404,
                        "section_not_found",
                        "Target section was not found in this course.",
                    )
            for name in request.model_fields_set:
                setattr(lesson, name, getattr(request, name))
            await session.flush()
        return lesson

    async def delete_lesson(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        lesson_id: UUID,
    ) -> None:
        async with session.begin():
            lesson = await self.owned_lesson(
                session,
                owner_id,
                course_id,
                lesson_id,
            )
            processing_result = await session.execute(
                select(IngestionJob.id).where(
                    IngestionJob.lesson_id == lesson_id,
                    IngestionJob.status == "processing",
                )
            )
            if processing_result.scalar_one_or_none() is not None:
                raise APIError(
                    409,
                    "lesson_ingestion_in_progress",
                    "A lesson cannot be deleted while ingestion is processing.",
                )
            await session.delete(lesson)

    async def _owned_course(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
    ) -> Course:
        result = await session.execute(
            select(Course).where(
                Course.id == course_id,
                Course.owner_id == owner_id,
            )
        )
        course = result.scalar_one_or_none()
        if course is None:
            raise APIError(404, "course_not_found", "Course was not found.")
        return course

    async def _owned_section(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        section_id: UUID,
    ) -> Section:
        result = await session.execute(
            select(Section)
            .join(Course, Course.id == Section.course_id)
            .where(
                Section.id == section_id,
                Section.course_id == course_id,
                Course.owner_id == owner_id,
            )
        )
        section = result.scalar_one_or_none()
        if section is None:
            raise APIError(404, "section_not_found", "Section was not found.")
        return section

    async def owned_lesson(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        lesson_id: UUID,
    ) -> Lesson:
        result = await session.execute(
            select(Lesson)
            .join(Section, Section.id == Lesson.section_id)
            .join(Course, Course.id == Section.course_id)
            .where(
                Lesson.id == lesson_id,
                Course.id == course_id,
                Course.owner_id == owner_id,
            )
        )
        lesson = result.scalar_one_or_none()
        if lesson is None:
            raise APIError(404, "lesson_not_found", "Lesson was not found.")
        return lesson
