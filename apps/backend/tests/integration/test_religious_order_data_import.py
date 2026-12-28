"""Integration coverage for the versioned religious-order starter dataset."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from src.domain.hagiography.models import Person, PublicationStatus
from src.infrastructure.db.import_religious_orders import import_dataset

DATASET = Path(__file__).parents[2] / "data" / "religious-orders"


@pytest.mark.asyncio
async def test_import_skips_soft_deleted_person_without_recreating_reserved_slug(
    db_session: AsyncSession,
    test_engine: AsyncEngine,
) -> None:
    deleted_at = datetime(2026, 12, 1, tzinfo=UTC)
    soft_deleted_faustina = Person(
        slug="sw-faustyna-kowalska",
        canonical_name="Św. Faustyna Kowalska",
        person_type="saint",
        status=PublicationStatus.PUBLISHED.value,
        gender="female",
        deleted_at=deleted_at,
    )
    db_session.add(soft_deleted_faustina)
    await db_session.commit()

    first_import = await import_dataset(DATASET, engine=test_engine)
    second_import = await import_dataset(DATASET, engine=test_engine)

    persisted = list(
        (
            await db_session.scalars(
                select(Person).where(Person.slug == "sw-faustyna-kowalska")
            )
        ).all()
    )
    assert len(persisted) == 1
    assert persisted[0].id == soft_deleted_faustina.id
    assert persisted[0].deleted_at == deleted_at
    assert first_import.persons_existing == 1
    assert second_import.persons_existing == 2
    assert first_import.persons_created == 1
    assert second_import.persons_created == 0
