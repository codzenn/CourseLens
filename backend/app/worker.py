import asyncio
import logging
from time import monotonic

from sqlalchemy import select

from app.api.services.uploads import (
    IngestionJobProcessor,
    requeue_stale_ingestion_jobs,
)
from app.db.session import async_session_factory, engine
from app.embeddings.service import QwenEmbeddingService
from app.models import IngestionJob

logger = logging.getLogger(__name__)
POLL_INTERVAL_SECONDS = 2
POLL_BATCH_SIZE = 10
RECOVERY_INTERVAL_SECONDS = 60


async def run_worker() -> None:
    """Poll durable PostgreSQL jobs; multiple worker replicas may run safely."""

    processor = IngestionJobProcessor(
        async_session_factory,
        QwenEmbeddingService(),
    )
    last_recovery = 0.0
    try:
        while True:
            async with async_session_factory() as session:
                if monotonic() - last_recovery >= RECOVERY_INTERVAL_SECONDS:
                    recovered_count = await requeue_stale_ingestion_jobs(session)
                    if recovered_count:
                        logger.warning(
                            "Requeued %s stale transcript ingestion jobs.",
                            recovered_count,
                        )
                    last_recovery = monotonic()
                result = await session.execute(
                    select(IngestionJob.id)
                    .where(IngestionJob.status == "queued")
                    .order_by(IngestionJob.created_at, IngestionJob.id)
                    .limit(POLL_BATCH_SIZE)
                )
                job_ids = list(result.scalars().all())

            if not job_ids:
                await asyncio.sleep(POLL_INTERVAL_SECONDS)
                continue

            for job_id in job_ids:
                try:
                    await processor.process(job_id)
                except Exception:
                    logger.exception("Ingestion worker failed to process a job.")
    finally:
        await engine.dispose()


def main() -> None:
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
