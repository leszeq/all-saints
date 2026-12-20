"""The crawler index exposes content eligibility without leaking profile text."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.commands.persons import PersonCreateSchema
from src.application.services.person_service import PersonService


@pytest.mark.asyncio
async def test_public_index_marks_only_profiles_with_substantive_text(
    db_session: AsyncSession,
    async_client: AsyncClient,
) -> None:
    service = PersonService(db_session)
    empty = await service.create_person(PersonCreateSchema(canonical_name="Pusty profil indeksu"))
    empty.status = "published"
    whitespace = await service.create_person(
        PersonCreateSchema(
            canonical_name="Profil indeksu z białym tekstem",
            summary_pl="   \n  ",
        )
    )
    whitespace.status = "published"
    substantial = await service.create_person(
        PersonCreateSchema(
            canonical_name="Profil indeksu z biografią",
            biography_pl="Krótka, ale merytoryczna biografia do publicznego indeksu.",
        )
    )
    substantial.status = "published"
    await db_session.commit()

    response = await async_client.get("/api/v1/public-index/persons")

    assert response.status_code == 200
    by_slug = {item["slug"]: item for item in response.json()["items"]}
    assert by_slug[str(empty.slug)]["indexable"] is False
    assert by_slug[str(whitespace.slug)]["indexable"] is False
    assert by_slug[str(substantial.slug)]["indexable"] is True
    assert "Krótka, ale merytoryczna" not in response.text

