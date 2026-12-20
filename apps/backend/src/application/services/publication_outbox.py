"""Outbox event creation for changes to public person projections."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.domain.hagiography.models import Person
from src.domain.outbox.models import OutboxEvent


def enqueue_public_profile_changed(
    db: AsyncSession,
    person: Person,
    *,
    action: str,
    revision_id: UUID | None = None,
) -> OutboxEvent:
    """Persist a sitemap projection event in the caller's current transaction."""
    event = OutboxEvent(
        event_type="public_profile.changed",
        schema_version=1,
        entity_id=person.id,
        revision_id=revision_id,
        payload={"action": action, "slug": person.slug},
    )
    db.add(event)
    return event
