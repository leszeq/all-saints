"""Public, localized person catalogue endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.services.person_localization import resolve_person_content
from src.application.services.person_query_service import (
    PersonQueryService,
    public_revision_number,
    public_revision_payload,
)
from src.application.services.person_source_service import PersonSourceService
from src.domain.hagiography.models import (
    Era,
    EraPeriod,
    Gender,
    PatronageGroup,
    Person,
    PersonSort,
    PersonType,
)
from src.infrastructure.db.session import get_db_session
from src.presentation.api.v1.persons.schemas import (
    PersonDetailSchema,
    PersonFacetCountSchema,
    PersonFacetCountsSchema,
    PersonListItemSchema,
    PersonListResponseSchema,
    PersonLocalizedSummarySchema,
    PersonPublicContentVersionSchema,
    PersonPublicProfileSchema,
    PersonPublicQualitySummarySchema,
    PersonPublicReviewSummarySchema,
    PersonPublicSourceSummarySchema,
)
from src.presentation.api.v1.sources.public_schemas import PublicPersonSourceSchema

router = APIRouter()

LOCALE_QUERY = Query(
    min_length=2,
    max_length=35,
    pattern=r"^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})*$",
    description="Requested BCP 47 content locale; falls back to the primary language and Polish",
)


def _localized_list_item(person: Person, locale: str) -> PersonListItemSchema:
    payload = PersonListItemSchema.model_validate(person)
    content = resolve_person_content(person, locale)
    summary = PersonLocalizedSummarySchema.model_validate(content.model_dump())
    return payload.model_copy(update={"localized_content": summary})


def _localized_detail(person: Person, locale: str) -> PersonDetailSchema:
    payload = PersonDetailSchema.model_validate(person)
    return payload.model_copy(update={"localized_content": resolve_person_content(person, locale)})


def _public_profile(
    person: Person,
    locale: str,
    sources: list[PublicPersonSourceSchema],
    *,
    source_total: int,
    source_primary: int,
    source_online: int,
    content_version: PersonPublicContentVersionSchema,
    last_reviewed_at: datetime | None,
    sources_page: int,
    sources_per_page: int,
    sources_pages: int,
) -> PersonPublicProfileSchema:
    """Build a public projection from application data, never from raw relations."""
    detail = _localized_detail(person, locale)
    content = detail.localized_content
    source_summary = PersonPublicSourceSummarySchema(
        total=source_total,
        primary=source_primary,
        with_online_link=source_online,
    )
    quality_summary = PersonPublicQualitySummarySchema(
        has_summary=bool(content and content.summary),
        has_biography=bool(content and content.biography),
        has_recognition=detail.beatification is not None or detail.canonization is not None,
        has_relational_context=bool(detail.patronages or detail.orders),
    )
    review_summary = PersonPublicReviewSummarySchema(
        source_count=source_total,
        content_version=content_version,
        last_reviewed_at=last_reviewed_at,
    )
    return PersonPublicProfileSchema.model_validate(
        {
            **detail.model_dump(),
            "sources": sources,
            "quality_summary": quality_summary,
            "source_summary": source_summary,
            "review_summary": review_summary,
            "sources_page": sources_page,
            "sources_per_page": sources_per_page,
            "sources_pages": sources_pages,
        }
    )


async def list_persons(
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 20,
    search: str | None = Query(None, min_length=2, max_length=200),
    person_type: Annotated[
        list[PersonType] | None, Query(description="One or more Church recognition types")
    ] = None,
    gender: Annotated[list[Gender] | None, Query(description="One or more genders")] = None,
    era: Annotated[list[Era] | None, Query(description="One or more historical eras")] = None,
    period: Annotated[
        list[EraPeriod] | None, Query(description="One or more public timeline groups")
    ] = None,
    patronage: Annotated[
        list[PatronageGroup] | None,
        Query(description="One or more public patronage discovery groups"),
    ] = None,
    country_id: uuid.UUID | None = None,
    birth_country_id: uuid.UUID | None = None,
    death_country_id: uuid.UUID | None = None,
    nationality_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
    occupation_id: uuid.UUID | None = None,
    birth_year_from: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    birth_year_to: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    death_year_from: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    death_year_to: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    is_featured: bool | None = None,
    sort: PersonSort = PersonSort.NAME_ASC,
    locale: Annotated[str, LOCALE_QUERY] = "pl",
    db: AsyncSession = Depends(get_db_session),
) -> PersonListResponseSchema:
    """List published persons with optional filters."""
    items, total = await PersonQueryService(db).list_persons(
        page=page,
        per_page=per_page,
        search=search,
        person_type=person_type,
        gender=gender,
        era=era,
        period=period,
        patronage=patronage,
        country_id=country_id,
        birth_country_id=birth_country_id,
        death_country_id=death_country_id,
        nationality_id=nationality_id,
        order_id=order_id,
        occupation_id=occupation_id,
        birth_year_from=birth_year_from,
        birth_year_to=birth_year_to,
        death_year_from=death_year_from,
        death_year_to=death_year_to,
        is_featured=is_featured,
        published_only=True,
        sort=sort,
        include_translations=True,
    )

    pages = -(-total // per_page) if total > 0 else 1
    return PersonListResponseSchema(
        items=[_localized_list_item(person, locale) for person in items],
        total=total,
        page=page,
        per_page=per_page,
        pages=pages,
    )


@router.get(
    "/facets",
    response_model=PersonFacetCountsSchema,
    summary="Count public person discovery facets",
    description="Return relational facet counts for the published catalogue after the supplied filters.",
)
async def list_person_facets(
    search: str | None = Query(None, min_length=2, max_length=200),
    person_type: Annotated[
        list[PersonType] | None, Query(description="One or more Church recognition types")
    ] = None,
    gender: Annotated[list[Gender] | None, Query(description="One or more genders")] = None,
    era: Annotated[list[Era] | None, Query(description="One or more historical eras")] = None,
    period: Annotated[
        list[EraPeriod] | None, Query(description="One or more public timeline groups")
    ] = None,
    patronage: Annotated[
        list[PatronageGroup] | None,
        Query(description="One or more public patronage discovery groups"),
    ] = None,
    country_id: uuid.UUID | None = None,
    birth_country_id: uuid.UUID | None = None,
    death_country_id: uuid.UUID | None = None,
    nationality_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
    occupation_id: uuid.UUID | None = None,
    birth_year_from: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    birth_year_to: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    death_year_from: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    death_year_to: Annotated[int | None, Query(ge=-5000, le=2100)] = None,
    is_featured: bool | None = None,
    db: AsyncSession = Depends(get_db_session),
) -> PersonFacetCountsSchema:
    """Return counts from the same published result set as ``GET /persons``."""
    counts = await PersonQueryService(db).list_person_facets(
        search=search,
        person_type=person_type,
        gender=gender,
        era=era,
        period=period,
        patronage=patronage,
        country_id=country_id,
        birth_country_id=birth_country_id,
        death_country_id=death_country_id,
        nationality_id=nationality_id,
        order_id=order_id,
        occupation_id=occupation_id,
        birth_year_from=birth_year_from,
        birth_year_to=birth_year_to,
        death_year_from=death_year_from,
        death_year_to=death_year_to,
        is_featured=is_featured,
    )

    def serialize(items: list[tuple[uuid.UUID, int]]) -> list[PersonFacetCountSchema]:
        return [PersonFacetCountSchema(id=facet_id, count=count) for facet_id, count in items]

    return PersonFacetCountsSchema(
        total=counts.total,
        orders=serialize(counts.orders),
        occupations=serialize(counts.occupations),
        birth_countries=serialize(counts.birth_countries),
        death_countries=serialize(counts.death_countries),
        nationalities=serialize(counts.nationalities),
    )


@router.get(
    "/{id_or_slug}",
    response_model=PersonPublicProfileSchema,
    summary="Get person detail",
    description="Fetch a single person by UUID or URL slug.",
)
async def get_person(
    id_or_slug: str,
    locale: Annotated[str, LOCALE_QUERY] = "pl",
    sources_page: Annotated[int, Query(ge=1)] = 1,
    sources_per_page: Annotated[int, Query(ge=1, le=100)] = 24,
    db: AsyncSession = Depends(get_db_session),
) -> PersonPublicProfileSchema | RedirectResponse:
    """Fetch a published person with localized content."""
    person = await PersonQueryService(db).get_by_id_or_slug(
        id_or_slug,
        published_only=True,
        include_translations=True,
    )
    if person is None:
        redirect_person = await PersonQueryService(db).get_public_slug_redirect(id_or_slug)
        if redirect_person is not None:
            return RedirectResponse(
                url=f"/api/v1/persons/{redirect_person.slug}",
                status_code=status.HTTP_301_MOVED_PERMANENTLY,
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Osoba nie została znaleziona",
        )
    if id_or_slug != person.slug:
        return RedirectResponse(
            url=f"/api/v1/persons/{person.slug}",
            status_code=status.HTTP_301_MOVED_PERMANENTLY,
        )
    source_page = await PersonSourceService(db).list_public_sources_page(
        person.id,
        page=sources_page,
        per_page=sources_per_page,
        revision_payload=public_revision_payload(person),
    )
    sources = [PublicPersonSourceSchema.from_link(link) for link in source_page.sources]
    source_pages = max(1, -(-source_page.total // source_page.per_page))
    last_reviewed_at = await PersonQueryService(db).get_publication_decided_at(person)
    revision_number = public_revision_number(person)
    content_version = PersonPublicContentVersionSchema(
        kind="revision" if revision_number is not None else "legacy",
        number=revision_number if revision_number is not None else person.version,
    )
    return _public_profile(
        person,
        locale,
        sources,
        source_total=source_page.total,
        source_primary=source_page.primary,
        source_online=source_page.with_online_link,
        content_version=content_version,
        last_reviewed_at=last_reviewed_at,
        sources_page=source_page.page,
        sources_per_page=source_page.per_page,
        sources_pages=source_pages,
    )
