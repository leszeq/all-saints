"""Retryable dispatcher for transactional public projection events."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import httpx
from celery.utils.log import get_task_logger
from sqlalchemy import or_, select

from src.core.config import settings
from src.domain.outbox.models import OutboxEvent
from src.infrastructure.db.session import get_session_factory
from src.workers.async_runner import run_async as _run_async
from src.workers.task_decorators import typed_shared_task

logger = get_task_logger(__name__)
_BATCH_SIZE = 50
_LOCK_LEASE = timedelta(minutes=2)


async def _claim_pending_events() -> list[UUID]:
    now = datetime.now(UTC)
    session_factory = get_session_factory()
    async with session_factory() as session:
        result = await session.execute(
            select(OutboxEvent)
            .where(
                OutboxEvent.event_type == "public_profile.changed",
                OutboxEvent.processed_at.is_(None),
                OutboxEvent.available_at <= now,
                or_(OutboxEvent.locked_at.is_(None), OutboxEvent.locked_at < now - _LOCK_LEASE),
            )
            .order_by(OutboxEvent.occurred_at, OutboxEvent.id)
            .limit(_BATCH_SIZE)
            .with_for_update(skip_locked=True)
        )
        events = list(result.scalars())
        for event in events:
            event.locked_at = now
            event.attempts += 1
        await session.commit()
        return [event.id for event in events]


async def _record_delivery(event_ids: list[UUID], *, error: str | None = None) -> None:
    if not event_ids:
        return
    now = datetime.now(UTC)
    session_factory = get_session_factory()
    async with session_factory() as session:
        result = await session.execute(
            select(OutboxEvent).where(OutboxEvent.id.in_(event_ids)).with_for_update()
        )
        for event in result.scalars():
            event.locked_at = None
            if error is None:
                event.processed_at = now
                event.last_error = None
            else:
                delay_seconds = min(2 ** min(event.attempts, 8), 300)
                event.available_at = now + timedelta(seconds=delay_seconds)
                event.last_error = error[:500]
        await session.commit()


async def _dispatch_public_index_events() -> dict[str, int | str]:
    event_ids = await _claim_pending_events()
    if not event_ids:
        return {"status": "idle", "events": 0}

    if not settings.PUBLIC_INDEX_REVALIDATION_SECRET:
        await _record_delivery(event_ids, error="PUBLIC_INDEX_REVALIDATION_SECRET is not configured")
        logger.error("public index outbox is pending: revalidation secret is not configured")
        return {"status": "retry_scheduled", "events": len(event_ids)}

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                settings.PUBLIC_INDEX_REVALIDATION_URL,
                headers={"Authorization": f"Bearer {settings.PUBLIC_INDEX_REVALIDATION_SECRET}"},
            )
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        # Keep response bodies out of logs and the durable error field.
        error = f"projection endpoint returned HTTP {exc.response.status_code}"
        await _record_delivery(event_ids, error=error)
        logger.warning("public index projection failed: status=%s events=%d", exc.response.status_code, len(event_ids))
        return {"status": "retry_scheduled", "events": len(event_ids)}
    except httpx.HTTPError as exc:
        error = f"projection endpoint unavailable: {type(exc).__name__}"
        await _record_delivery(event_ids, error=error)
        logger.warning("public index projection unavailable: error=%s events=%d", type(exc).__name__, len(event_ids))
        return {"status": "retry_scheduled", "events": len(event_ids)}

    await _record_delivery(event_ids)
    logger.info("public index projection refreshed: events=%d", len(event_ids))
    return {"status": "processed", "events": len(event_ids)}


@typed_shared_task(name="src.workers.tasks.outbox.dispatch_public_index_events", queue="default")
def dispatch_public_index_events() -> dict[str, int | str]:
    """Deliver pending public-index invalidations at least once."""
    return _run_async(_dispatch_public_index_events())
