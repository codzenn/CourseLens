from datetime import UTC, datetime, timedelta
from math import ceil
from uuid import UUID

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import APIError
from app.models import RateLimitCounter


async def enforce_rate_limit(
    session: AsyncSession,
    owner_id: UUID,
    scope: str,
    requests_per_minute: int,
) -> None:
    """Atomically account for one request in a shared PostgreSQL time window."""

    now = datetime.now(UTC)
    window = timedelta(minutes=1)
    counter = RateLimitCounter.__table__
    expired = counter.c.window_started_at <= now - window
    statement = (
        insert(RateLimitCounter)
        .values(
            owner_id=owner_id,
            scope=scope,
            window_started_at=now,
            request_count=1,
        )
        .on_conflict_do_update(
            index_elements=[RateLimitCounter.owner_id, RateLimitCounter.scope],
            set_={
                "window_started_at": case(
                    (expired, now),
                    else_=counter.c.window_started_at,
                ),
                "request_count": case(
                    (expired, 1),
                    else_=counter.c.request_count + 1,
                ),
            },
        )
        .returning(
            RateLimitCounter.window_started_at,
            RateLimitCounter.request_count,
        )
    )
    async with session.begin():
        result = await session.execute(statement)
        window_started_at, request_count = result.one()

    if request_count > requests_per_minute:
        retry_after = max(
            1,
            ceil((window_started_at + window - now).total_seconds()),
        )
        raise APIError(
            429,
            "rate_limit_exceeded",
            "Request rate limit exceeded. Please retry shortly.",
            headers={"Retry-After": str(retry_after)},
        )
