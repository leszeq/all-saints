"""Publication writes durable projection events in its database transaction."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.commands.persons import PersonCreateSchema, PersonUpdateSchema
from src.application.services.person_service import PersonService
from src.domain.outbox.models import OutboxEvent


@pytest.mark.asyncio
async def test_publish_transition_persists_public_projection_outbox_event(
    db_session: AsyncSession,
) -> None:
    person = await PersonService(db_session).create_person(
        PersonCreateSchema(canonical_name="Profil z outboxem", summary_pl="Krótki opis profilu")
    )

    await PersonService(db_session).update_person(
        person,
        PersonUpdateSchema(status="published", expected_version=1),
        allow_status_change=True,
        allow_published_update=True,
    )
    await db_session.flush()

    event = await db_session.scalar(
        select(OutboxEvent).where(
            OutboxEvent.event_type == "public_profile.changed",
            OutboxEvent.entity_id == person.id,
        )
    )
    assert event is not None
    assert event.revision_id is None
    assert event.payload == {"action": "published", "slug": person.slug}
    assert event.processed_at is None

