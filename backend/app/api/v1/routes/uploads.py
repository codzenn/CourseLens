from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    UploadFile,
    status,
)
from pydantic import ValidationError
from sqlalchemy import select

from app.api.dependencies import (
    DatabaseSession,
    get_current_owner,
    get_embedding_service,
    get_settings,
)
from app.api.errors import APIError
from app.api.schemas import (
    COMMON_API_RESPONSES,
    APIResponse,
    IngestionJobResponse,
    UploadBatchResponse,
    UploadManifest,
)
from app.api.services.uploads import (
    IngestionJobProcessor,
    SubtitleUpload,
    SubtitleUploadApplicationService,
    retry_ingestion_job,
    validate_single_upload_size,
    validate_subtitle_upload,
    validate_upload_totals,
)
from app.core.config import Settings
from app.db.session import async_session_factory
from app.embeddings.service import QwenEmbeddingService
from app.models import Course, IngestionJob

router = APIRouter(
    tags=["Lesson ingestion"],
    responses=COMMON_API_RESPONSES,
)


def get_upload_service() -> SubtitleUploadApplicationService:
    return SubtitleUploadApplicationService()


def get_ingestion_processor(
    embedding_service: Annotated[
        QwenEmbeddingService,
        Depends(get_embedding_service),
    ],
) -> IngestionJobProcessor:
    return IngestionJobProcessor(
        async_session_factory,
        embedding_service,
    )


@router.post(
    "/courses/{course_id}/lessons/uploads",
    response_model=APIResponse[UploadBatchResponse],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload lesson subtitle files",
    description=(
        "Accepts UTF-8 SRT/VTT files and a JSON manifest with one section, title, "
        "and position per file. Ingestion runs after the accepted response."
    ),
    responses={
        202: {
            "description": "Files validated and queued.",
            "content": {
                "application/json": {
                    "example": {
                        "data": {
                            "jobs": [
                                {
                                    "id": "c0a80123-0000-4000-8000-000000000001",
                                    "lesson_id": "c0a80123-0000-4000-8000-000000000002",
                                    "status": "queued",
                                    "progress_percent": 0,
                                    "attempts": 0,
                                    "max_attempts": 3,
                                    "error_message": None,
                                }
                            ],
                            "reused": 0,
                        }
                    }
                }
            },
        },
        413: {"description": "Upload size or file-count limit exceeded."},
        415: {"description": "Unsupported file extension."},
        422: {"description": "Invalid UTF-8 or subtitle contents."},
    },
)
async def upload_lesson_subtitles(
    course_id: UUID,
    background_tasks: BackgroundTasks,
    session: DatabaseSession,
    owner_id: Annotated[UUID, Depends(get_current_owner)],
    files: Annotated[list[UploadFile], File(description="SRT/VTT transcript files")],
    manifest_json: Annotated[
        str,
        Form(
            alias="manifest",
            description='JSON object: {"lessons":[{"section_id":"...","title":"...","position":0}]}',
        ),
    ],
    configured: Annotated[Settings, Depends(get_settings)],
    upload_service: Annotated[
        SubtitleUploadApplicationService,
        Depends(get_upload_service),
    ],
    processor: Annotated[IngestionJobProcessor, Depends(get_ingestion_processor)],
) -> APIResponse[UploadBatchResponse]:
    try:
        manifest = UploadManifest.model_validate_json(manifest_json)
    except ValidationError as exc:
        raise APIError(
            422,
            "invalid_upload_manifest",
            "The upload manifest is invalid.",
            [
                {
                    "location": list(error["loc"]),
                    "message": error["msg"],
                    "type": error["type"],
                }
                for error in exc.errors()
            ],
        ) from exc
    if len(files) != len(manifest.lessons):
        raise APIError(
            422,
            "upload_manifest_mismatch",
            "Each uploaded file must have exactly one manifest entry.",
        )
    validate_upload_totals(configured, len(files), 0)

    uploads: list[SubtitleUpload] = []
    total_bytes = 0
    for file, item in zip(files, manifest.lessons, strict=True):
        try:
            raw_content = await file.read(configured.api_max_upload_bytes + 1)
            validate_single_upload_size(configured, len(raw_content))
            total_bytes += len(raw_content)
            validate_upload_totals(configured, len(files), total_bytes)
            uploads.append(validate_subtitle_upload(file.filename, raw_content, item))
        finally:
            await file.close()

    jobs, queued_ids, reused = await upload_service.create_jobs(
        session,
        owner_id,
        course_id,
        uploads,
    )
    for job_id in queued_ids:
        background_tasks.add_task(processor.process, job_id)

    return APIResponse(
        data=UploadBatchResponse(
            jobs=[IngestionJobResponse.model_validate(job) for job in jobs],
            reused=reused,
        )
    )


@router.get(
    "/courses/{course_id}/ingestion-jobs/{job_id}",
    response_model=APIResponse[IngestionJobResponse],
    summary="Get ingestion job status",
)
async def get_ingestion_job(
    course_id: UUID,
    job_id: UUID,
    session: DatabaseSession,
    owner_id: Annotated[UUID, Depends(get_current_owner)],
) -> APIResponse[IngestionJobResponse]:
    result = await session.execute(
        select(IngestionJob)
        .join(Course, Course.id == IngestionJob.course_id)
        .where(
            IngestionJob.id == job_id,
            IngestionJob.course_id == course_id,
            Course.owner_id == owner_id,
        )
    )
    job = result.scalar_one_or_none()
    if job is None:
        raise APIError(404, "ingestion_job_not_found", "Ingestion job was not found.")
    return APIResponse(data=IngestionJobResponse.model_validate(job))


@router.post(
    "/courses/{course_id}/ingestion-jobs/{job_id}/retry",
    response_model=APIResponse[IngestionJobResponse],
    status_code=status.HTTP_202_ACCEPTED,
    summary="Retry an ingestion job",
)
async def retry_job(
    course_id: UUID,
    job_id: UUID,
    background_tasks: BackgroundTasks,
    session: DatabaseSession,
    owner_id: Annotated[UUID, Depends(get_current_owner)],
    processor: Annotated[IngestionJobProcessor, Depends(get_ingestion_processor)],
) -> APIResponse[IngestionJobResponse]:
    job = await retry_ingestion_job(
        session,
        owner_id,
        course_id,
        job_id,
    )
    background_tasks.add_task(processor.process, job.id)
    return APIResponse(data=IngestionJobResponse.model_validate(job))
