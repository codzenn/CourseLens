from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencies import DatabaseSession, get_current_owner
from app.api.schemas import (
    COMMON_API_RESPONSES,
    APIResponse,
    CourseCreate,
    CourseListItem,
    CoursePatch,
    CourseResponse,
    LessonPatch,
    LessonResponse,
    SectionCreate,
    SectionPatch,
    SectionResponse,
)
from app.api.services.courses import CourseApplicationService

router = APIRouter(
    prefix="/courses",
    tags=["Courses"],
    responses=COMMON_API_RESPONSES,
)


def get_course_service() -> CourseApplicationService:
    return CourseApplicationService()


CourseService = Annotated[CourseApplicationService, Depends(get_course_service)]
CurrentOwner = Annotated[UUID, Depends(get_current_owner)]


@router.post(
    "",
    response_model=APIResponse[CourseResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Create a course",
    description="Creates a course and optional initial sections for the authenticated owner.",
    responses={401: {"description": "Authentication required"}},
)
async def create_course(
    request: CourseCreate,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> APIResponse[CourseResponse]:
    course = await service.create_course(session, owner_id, request)
    return APIResponse(data=CourseResponse.model_validate(course))


@router.get(
    "",
    response_model=APIResponse[list[CourseListItem]],
    summary="List courses",
    description="Returns only courses owned by the authenticated principal.",
)
async def list_courses(
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> APIResponse[list[CourseListItem]]:
    courses = await service.list_courses(
        session,
        owner_id,
        offset=offset,
        limit=limit,
    )
    return APIResponse(
        data=[CourseListItem.model_validate(course) for course in courses]
    )


@router.get(
    "/{course_id}",
    response_model=APIResponse[CourseResponse],
    summary="Get course details",
    description="Returns course details, ordered sections, and lesson metadata.",
)
async def get_course(
    course_id: UUID,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> APIResponse[CourseResponse]:
    course = await service.get_course(session, owner_id, course_id)
    return APIResponse(data=CourseResponse.model_validate(course))


@router.patch(
    "/{course_id}",
    response_model=APIResponse[CourseResponse],
    summary="Update a course",
    description="Partially updates the course title and/or description.",
)
async def update_course(
    course_id: UUID,
    request: CoursePatch,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> APIResponse[CourseResponse]:
    course = await service.update_course(
        session,
        owner_id,
        course_id,
        request,
    )
    return APIResponse(data=CourseResponse.model_validate(course))


@router.delete(
    "/{course_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a course",
    description="Deletes an owned course and its sections, lessons, chunks, jobs, and conversations.",
)
async def delete_course(
    course_id: UUID,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> Response:
    await service.delete_course(session, owner_id, course_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{course_id}/sections",
    response_model=APIResponse[SectionResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Add a course section",
)
async def create_section(
    course_id: UUID,
    request: SectionCreate,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> APIResponse[SectionResponse]:
    section = await service.create_section(
        session,
        owner_id,
        course_id,
        request,
    )
    return APIResponse(data=SectionResponse.model_validate(section))


@router.patch(
    "/{course_id}/sections/{section_id}",
    response_model=APIResponse[SectionResponse],
    summary="Update a course section",
)
async def update_section(
    course_id: UUID,
    section_id: UUID,
    request: SectionPatch,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> APIResponse[SectionResponse]:
    section = await service.update_section(
        session,
        owner_id,
        course_id,
        section_id,
        request,
    )
    return APIResponse(data=SectionResponse.model_validate(section))


@router.delete(
    "/{course_id}/sections/{section_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a course section",
)
async def delete_section(
    course_id: UUID,
    section_id: UUID,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> Response:
    await service.delete_section(
        session,
        owner_id,
        course_id,
        section_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/{course_id}/lessons/{lesson_id}",
    response_model=APIResponse[LessonResponse],
    summary="Update lesson organization",
    description="Updates an owned lesson's title, position, or section.",
)
async def update_lesson(
    course_id: UUID,
    lesson_id: UUID,
    request: LessonPatch,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> APIResponse[LessonResponse]:
    lesson = await service.update_lesson(
        session,
        owner_id,
        course_id,
        lesson_id,
        request,
    )
    return APIResponse(data=LessonResponse.model_validate(lesson))


@router.delete(
    "/{course_id}/lessons/{lesson_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a lesson",
    description="Deletes an owned lesson and its transcript chunks and ingestion jobs.",
)
async def delete_lesson(
    course_id: UUID,
    lesson_id: UUID,
    session: DatabaseSession,
    owner_id: CurrentOwner,
    service: CourseService,
) -> Response:
    await service.delete_lesson(
        session,
        owner_id,
        course_id,
        lesson_id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
