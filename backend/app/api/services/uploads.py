import asyncio
import hashlib
import logging
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import PurePosixPath
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.errors import APIError
from app.api.schemas import UploadManifestItem
from app.core.config import Settings
from app.embeddings.service import QwenEmbeddingService
from app.ingestion.parsers import parse_subtitle
from app.ingestion.service import LessonIngestionService
from app.models import Course, IngestionJob, Lesson, Section

logger = logging.getLogger(__name__)
FILENAME_CONTROL_PATTERN = re.compile(r"[\x00-\x1f\x7f]")
STALE_PROCESSING_RETRY_AFTER = timedelta(minutes=30)


@dataclass(frozen=True)
class SubtitleUpload:
    filename: str
    content: str
    content_sha256: str
    source_format: str
    manifest: UploadManifestItem


@dataclass(frozen=True)
class ClaimedIngestionJob:
    lesson_id: UUID
    source_content: str | None
    attempt: int
    max_attempts: int


def safe_original_filename(filename: str | None) -> str:
    """Keep only a printable basename; never use upload names as paths."""

    if not filename:
        raise APIError(422, "invalid_filename", "Each uploaded file needs a filename.")
    basename = PurePosixPath(filename.replace("\\", "/")).name
    basename = FILENAME_CONTROL_PATTERN.sub("", basename).strip()
    if not basename or basename in {".", ".."} or len(basename) > 512:
        raise APIError(422, "invalid_filename", "The uploaded filename is invalid.")
    return basename


def validate_subtitle_upload(
    filename: str | None,
    raw_content: bytes,
    manifest: UploadManifestItem,
) -> SubtitleUpload:
    """Check extension, UTF-8 encoding, and actual subtitle syntax."""

    safe_name = safe_original_filename(filename)
    suffix = PurePosixPath(safe_name).suffix.casefold()
    if suffix not in {".srt", ".vtt"}:
        raise APIError(
            415,
            "unsupported_subtitle_format",
            "Only .srt and .vtt subtitle files are supported.",
        )
    try:
        content = raw_content.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError as exc:
        raise APIError(
            422,
            "invalid_text_encoding",
            "Subtitle files must be valid UTF-8.",
        ) from exc
    source_format = suffix[1:]
    try:
        parse_subtitle(content, source_format)
    except (ValueError, ValidationError) as exc:
        raise APIError(
            422,
            "invalid_subtitle_content",
            "The uploaded file is not a valid SRT/VTT transcript.",
        ) from exc
    return SubtitleUpload(
        filename=safe_name,
        content=content,
        content_sha256=hashlib.sha256(raw_content).hexdigest(),
        source_format=source_format,
        manifest=manifest,
    )


class SubtitleUploadApplicationService:
    """Validates owner/course scope and creates idempotent queued lesson jobs."""

    async def create_jobs(
        self,
        session: AsyncSession,
        owner_id: UUID,
        course_id: UUID,
        uploads: Sequence[SubtitleUpload],
    ) -> tuple[list[IngestionJob], set[UUID], int]:
        if not uploads:
            raise APIError(
                422, "empty_upload", "At least one subtitle file is required."
            )

        async with session.begin():
            course_result = await session.execute(
                select(Course).where(
                    Course.id == course_id,
                    Course.owner_id == owner_id,
                )
            )
            if course_result.scalar_one_or_none() is None:
                raise APIError(404, "course_not_found", "Course was not found.")

            section_ids = {upload.manifest.section_id for upload in uploads}
            section_result = await session.execute(
                select(Section.id).where(
                    Section.course_id == course_id,
                    Section.id.in_(section_ids),
                )
            )
            owned_section_ids = set(section_result.scalars().all())
            if owned_section_ids != section_ids:
                raise APIError(
                    404,
                    "section_not_found",
                    "One or more sections were not found in this course.",
                )

            requested_hashes = {upload.content_sha256 for upload in uploads}
            existing_result = await session.execute(
                select(IngestionJob).where(
                    IngestionJob.course_id == course_id,
                    IngestionJob.content_sha256.in_(requested_hashes),
                )
            )
            by_hash = {
                job.content_sha256: job for job in existing_result.scalars().all()
            }

            new_positions: set[tuple[UUID, int]] = set()
            seen_new_hashes: set[str] = set()
            new_uploads = []
            for upload in uploads:
                if (
                    upload.content_sha256 not in by_hash
                    and upload.content_sha256 not in seen_new_hashes
                ):
                    new_uploads.append(upload)
                    seen_new_hashes.add(upload.content_sha256)
            for upload in new_uploads:
                key = (upload.manifest.section_id, upload.manifest.position)
                if key in new_positions:
                    raise APIError(
                        409,
                        "duplicate_lesson_position",
                        "Lesson positions must be unique within each section.",
                    )
                new_positions.add(key)

            if new_positions:
                lesson_result = await session.execute(
                    select(Lesson.section_id, Lesson.position).where(
                        Lesson.section_id.in_(
                            {section_id for section_id, _ in new_positions}
                        ),
                        Lesson.position.in_(
                            {position for _, position in new_positions}
                        ),
                    )
                )
                occupied = set(lesson_result.all())
                if occupied.intersection(new_positions):
                    raise APIError(
                        409,
                        "lesson_position_conflict",
                        "A lesson already uses one of the requested positions.",
                    )

            jobs: list[IngestionJob] = []
            seen_hashes: dict[str, IngestionJob] = {}
            reused = 0
            for upload in uploads:
                existing = by_hash.get(upload.content_sha256) or seen_hashes.get(
                    upload.content_sha256
                )
                if existing is not None:
                    jobs.append(existing)
                    reused += 1
                    continue
                lesson = Lesson(
                    id=uuid4(),
                    section_id=upload.manifest.section_id,
                    title=upload.manifest.title.strip(),
                    position=upload.manifest.position,
                    original_filename=upload.filename,
                    source_format=upload.source_format,
                )
                job = IngestionJob(
                    course_id=course_id,
                    lesson_id=lesson.id,
                    content_sha256=upload.content_sha256,
                    source_content=upload.content,
                    status="queued",
                    progress_percent=0,
                    attempts=0,
                    max_attempts=3,
                )
                session.add(lesson)
                await session.flush()
                session.add(job)
                jobs.append(job)
                seen_hashes[upload.content_sha256] = job

            await session.flush()
            queued_ids = {job.id for job in jobs if job.status == "queued"}
        return jobs, queued_ids, reused


class IngestionJobProcessor:
    """Runs persisted jobs after the HTTP response and records status/progress."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        embedding_service: QwenEmbeddingService,
    ) -> None:
        self.session_factory = session_factory
        self.ingestion_service = LessonIngestionService(embedding_service)

    async def process(self, job_id: UUID) -> None:
        while True:
            claimed = await self._claim(job_id)
            if claimed is None:
                return
            try:
                await self._ingest(job_id, claimed)
                return
            except Exception:
                retry = claimed.attempt < claimed.max_attempts
                logger.exception(
                    "Transcript ingestion attempt failed for job %s",
                    job_id,
                )
                failure_values: dict[str, object] = {
                    "status": "queued" if retry else "failed",
                    "error_message": "Transcript processing failed. Retry or contact support.",
                }
                if retry:
                    failure_values["progress_percent"] = 0
                async with self.session_factory() as session, session.begin():
                    await session.execute(
                        update(IngestionJob)
                        .where(
                            IngestionJob.id == job_id,
                            IngestionJob.status == "processing",
                        )
                        .values(**failure_values)
                    )
                if retry:
                    await asyncio.sleep(0.25 * claimed.attempt)

    async def _claim(self, job_id: UUID) -> ClaimedIngestionJob | None:
        async with self.session_factory() as session, session.begin():
            result = await session.execute(
                update(IngestionJob)
                .where(
                    IngestionJob.id == job_id,
                    IngestionJob.status == "queued",
                )
                .values(
                    status="processing",
                    progress_percent=5,
                    attempts=IngestionJob.attempts + 1,
                    error_message=None,
                )
                .returning(
                    IngestionJob.lesson_id,
                    IngestionJob.source_content,
                    IngestionJob.attempts,
                    IngestionJob.max_attempts,
                )
            )
            row = result.one_or_none()
            if row is None:
                return None
            return ClaimedIngestionJob(
                lesson_id=row.lesson_id,
                source_content=row.source_content,
                attempt=row.attempts,
                max_attempts=row.max_attempts,
            )

    async def _ingest(
        self,
        job_id: UUID,
        payload: ClaimedIngestionJob,
    ) -> None:
        lesson_id = payload.lesson_id
        source_content = payload.source_content
        if source_content is None:
            raise TypeError("Queued ingestion job is missing its source payload.")

        async with self.session_factory() as session, session.begin():
            job = await session.get(IngestionJob, job_id)
            lesson = await session.get(Lesson, lesson_id)
            if job is None or lesson is None or job.status != "processing":
                raise RuntimeError("Queued ingestion job or lesson no longer exists.")
            transcript = parse_subtitle(source_content, lesson.source_format)

            async def report_progress(value: int) -> None:
                async with (
                    self.session_factory() as progress_session,
                    progress_session.begin(),
                ):
                    await progress_session.execute(
                        update(IngestionJob)
                        .where(
                            IngestionJob.id == job_id,
                            IngestionJob.status == "processing",
                        )
                        .values(progress_percent=value)
                    )

            await self.ingestion_service.ingest_lesson(
                session,
                lesson_id,
                transcript,
                progress_callback=report_progress,
            )
            lesson.duration_ms = max(cue.end_ms for cue in transcript.cues)
            job.status = "succeeded"
            job.progress_percent = 100
            job.source_content = None
            job.error_message = None


async def retry_ingestion_job(
    session: AsyncSession,
    owner_id: UUID,
    course_id: UUID,
    job_id: UUID,
) -> IngestionJob:
    """Requeue a failed job without creating a second lesson or chunk set."""

    async with session.begin():
        result = await session.execute(
            select(IngestionJob)
            .join(Course, Course.id == IngestionJob.course_id)
            .where(
                IngestionJob.id == job_id,
                IngestionJob.course_id == course_id,
                Course.owner_id == owner_id,
            )
            .with_for_update()
        )
        job = result.scalar_one_or_none()
        if job is None:
            raise APIError(
                404, "ingestion_job_not_found", "Ingestion job was not found."
            )
        stale_processing = (
            job.status == "processing"
            and job.updated_at < datetime.now(UTC) - STALE_PROCESSING_RETRY_AFTER
        )
        if job.status not in {"failed", "queued"} and not stale_processing:
            raise APIError(
                409,
                "ingestion_job_not_retryable",
                "Only failed, queued, or stale processing jobs can be retried.",
            )
        if job.source_content is None:
            raise APIError(
                409,
                "ingestion_source_unavailable",
                "The source file is no longer available for retry.",
            )
        job.status = "queued"
        job.progress_percent = 0
        job.attempts = 0
        job.error_message = None
        await session.flush()
    return job


async def requeue_stale_ingestion_jobs(session: AsyncSession) -> int:
    """Recover jobs abandoned by a process crash after a stale progress window."""

    cutoff = datetime.now(UTC) - STALE_PROCESSING_RETRY_AFTER
    async with session.begin():
        result = await session.execute(
            update(IngestionJob)
            .where(
                IngestionJob.status == "processing",
                IngestionJob.updated_at < cutoff,
            )
            .values(
                status=case(
                    (IngestionJob.attempts < IngestionJob.max_attempts, "queued"),
                    else_="failed",
                ),
                progress_percent=case(
                    (IngestionJob.attempts < IngestionJob.max_attempts, 0),
                    else_=IngestionJob.progress_percent,
                ),
                error_message="Ingestion worker stopped before the job completed.",
            )
            .returning(IngestionJob.id)
        )
        return len(result.scalars().all())


def validate_upload_totals(
    settings: Settings,
    file_count: int,
    total_bytes: int,
) -> None:
    if not 1 <= file_count <= settings.api_max_upload_files:
        raise APIError(
            413,
            "upload_file_count_exceeded",
            f"Upload must contain between 1 and {settings.api_max_upload_files} files.",
        )
    if total_bytes > settings.api_max_upload_batch_bytes:
        raise APIError(
            413,
            "upload_batch_too_large",
            "Combined subtitle upload size exceeds the configured batch limit.",
        )


def validate_single_upload_size(settings: Settings, size: int) -> None:
    if size > settings.api_max_upload_bytes:
        raise APIError(
            413,
            "upload_file_too_large",
            "Subtitle file exceeds the configured per-file size limit.",
        )
