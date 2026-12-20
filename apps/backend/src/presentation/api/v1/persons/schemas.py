"""Pydantic v2 schemas for the Person HTTP API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from src.application import person_models
from src.application.commands import persons as person_commands
from src.domain.hagiography.models import (
    Era,
    Gender,
    LiturgicalColor,
    PersonNameKind,
    PersonType,
    PublicationRevisionStatus,
    PublicationStatus,
)
from src.presentation.api.v1.sources.public_schemas import PublicPersonSourceSchema

# Input schemas are owned by the application layer and re-exported here to keep
# existing API imports and OpenAPI component names stable.
PersonAliasInputSchema = person_commands.PersonAliasInputSchema
PersonAvatarInputSchema = person_commands.PersonAvatarInputSchema
PersonBaseSchema = person_commands.PersonBaseSchema
PersonBeatificationInputSchema = person_commands.PersonBeatificationInputSchema
PersonCanonizationInputSchema = person_commands.PersonCanonizationInputSchema
PersonCreateSchema = person_commands.PersonCreateSchema
PersonPatronageInputSchema = person_commands.PersonPatronageInputSchema
PersonUpdateSchema = person_commands.PersonUpdateSchema
CreatePersonRevisionCommand = person_commands.CreatePersonRevisionCommand
RollbackPersonRevisionCommand = person_commands.RollbackPersonRevisionCommand
UpdatePersonRevisionCommand = person_commands.UpdatePersonRevisionCommand
PersonRevisionWorkflowCommand = person_commands.PersonRevisionWorkflowCommand
PersonRevisionReviewDecisionCommand = person_commands.PersonRevisionReviewDecisionCommand
PersonAvatarSchema = person_models.PersonAvatarSchema
PersonLastEditorSchema = person_models.PersonLastEditorSchema
PersonLocalizedContentSchema = person_models.PersonLocalizedContentSchema
PersonLocalizedSummarySchema = person_models.PersonLocalizedSummarySchema


class PersonPatronageSchema(BaseModel):
    """Patronage returned on public person lists and profiles."""

    id: uuid.UUID
    patronage_type: str
    name_pl: str
    name_en: str | None = None
    description: str | None = None
    is_official: bool

    model_config = ConfigDict(from_attributes=True)


class PersonAliasSchema(BaseModel):
    """Searchable alternative name returned on a person profile."""

    id: uuid.UUID
    value: str
    normalized_value: str
    language_code: str
    kind: PersonNameKind

    model_config = ConfigDict(from_attributes=True)


class PersonListItemSchema(BaseModel):
    """Lightweight schema for paginated lists."""

    id: uuid.UUID
    slug: str
    canonical_name: str
    canonical_name_en: str | None = None
    latin_name: str | None = None
    person_type: PersonType
    status: PublicationStatus
    gender: Gender
    era: Era | None = None
    birth_year: int | None = None
    death_year: int | None = None
    summary_pl: str | None = None
    iconographic_attributes: str | None = None
    patronages: list[PersonPatronageSchema] = Field(default_factory=list)
    liturgical_color: LiturgicalColor | None = None
    is_featured: bool
    avatar: PersonAvatarSchema | None = None
    localized_content: PersonLocalizedSummarySchema | None = None
    search_reason: str | None = Field(
        default=None,
        description="Stable reason code for the match when a search query is supplied",
    )
    search_match: str | None = Field(
        default=None,
        description="Public name that explains an exact search match",
    )
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PersonStateOfLifeSchema(BaseModel):
    """State-of-life label embedded in a person detail response."""

    id: uuid.UUID
    name_pl: str
    name_en: str
    name_la: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PersonReligiousCommunitySchema(BaseModel):
    """Religious community linked from a public person profile."""

    id: uuid.UUID
    slug: str
    name: str
    abbreviation: str | None = None
    community_type: str
    spiritual_family: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PersonOrderMembershipSchema(BaseModel):
    """A person's documented membership in a religious community."""

    entry_date: str | None = None
    exit_date: str | None = None
    is_founder: bool
    membership_type: str
    notes: str | None = None
    order: PersonReligiousCommunitySchema

    model_config = ConfigDict(from_attributes=True)


class PersonBeatificationSchema(BaseModel):
    """Beatification facts shown on a person profile when documented."""

    id: uuid.UUID
    beatification_date: str | None = None
    beatification_year: int | None = None

    model_config = ConfigDict(from_attributes=True)


class PersonCanonizationSchema(BaseModel):
    """Canonization facts shown on a person profile when documented."""

    id: uuid.UUID
    canonization_date: str | None = None
    canonization_year: int | None = None
    authority: str | None = None
    notes: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PersonDetailSchema(PersonListItemSchema):
    """Complete detail schema for single record view."""

    localized_content: PersonLocalizedContentSchema | None = None

    latin_name: str | None = None
    original_name: str | None = None
    surnames: str | None = None
    religious_name: str | None = None
    epithets: list[str] | None = None
    century: int | None = None

    birth_date: str | None = None
    death_date: str | None = None

    birth_place_id: uuid.UUID | None = None
    death_place_id: uuid.UUID | None = None
    birth_country_id: uuid.UUID | None = None
    death_country_id: uuid.UUID | None = None
    nationality_id: uuid.UUID | None = None
    state_of_life_id: uuid.UUID | None = None
    state_of_life: PersonStateOfLifeSchema | None = None
    aliases: list[PersonAliasSchema] = Field(default_factory=list)
    patronages: list[PersonPatronageSchema] = Field(default_factory=list)
    orders: list[PersonOrderMembershipSchema] = Field(default_factory=list)
    sources: list[PublicPersonSourceSchema] = Field(default_factory=list)
    beatification: PersonBeatificationSchema | None = None
    canonization: PersonCanonizationSchema | None = None

    biography_pl: str | None = None
    summary_en: str | None = None
    biography_en: str | None = None

    iconographic_attributes: str | None = None
    prayers: str | None = None
    works: str | None = None

    version: int
    external_ids: dict[str, Any] | None = None

    model_config = ConfigDict(from_attributes=True)


class PersonPublicQualitySummarySchema(BaseModel):
    """Publicly safe signals describing which profile sections are documented."""

    has_summary: bool
    has_biography: bool
    has_recognition: bool
    has_relational_context: bool


class PersonPublicSourceSummarySchema(BaseModel):
    """Small source summary used by the public profile without editorial scoring."""

    total: int
    primary: int
    with_online_link: int


class PersonPublicContentVersionSchema(BaseModel):
    """Identify the exact public content source for citation and support."""

    kind: Literal["revision", "legacy"]
    number: int = Field(gt=0)


class PersonPublicReviewSummarySchema(BaseModel):
    """Source coverage and actual publication decision metadata for a public profile."""

    source_count: int = 0
    content_version: PersonPublicContentVersionSchema | None = None
    last_reviewed_at: datetime | None = Field(
        default=None,
        description="Timestamp of the latest audited publication decision; retained API field name.",
    )


class PersonPublicProfileSchema(PersonDetailSchema):
    """Public profile contract with explicit section and citation metadata."""

    quality_summary: PersonPublicQualitySummarySchema
    source_summary: PersonPublicSourceSummarySchema
    review_summary: PersonPublicReviewSummarySchema = Field(
        default_factory=PersonPublicReviewSummarySchema
    )
    sources_page: int = 1
    sources_per_page: int = 24
    sources_pages: int = 1


class PersonListResponseSchema(BaseModel):
    """Paginated response wrapper."""

    items: list[PersonListItemSchema]
    total: int
    page: int
    per_page: int
    pages: int


class PersonFacetCountSchema(BaseModel):
    """Count for one relational discovery value."""

    id: uuid.UUID
    count: int


class PersonFacetCountsSchema(BaseModel):
    """Counts calculated from the same published set as the person catalogue."""

    total: int
    orders: list[PersonFacetCountSchema] = Field(default_factory=list)
    occupations: list[PersonFacetCountSchema] = Field(default_factory=list)
    birth_countries: list[PersonFacetCountSchema] = Field(default_factory=list)
    death_countries: list[PersonFacetCountSchema] = Field(default_factory=list)
    nationalities: list[PersonFacetCountSchema] = Field(default_factory=list)


class PublicIndexItemSchema(BaseModel):
    """Minimal public profile URL projection with a content-value SEO gate."""

    id: uuid.UUID
    slug: str
    updated_at: datetime
    indexable: bool

    model_config = ConfigDict(from_attributes=True)


class PublicIndexResponseSchema(BaseModel):
    """Cursor page of public profile URLs."""

    items: list[PublicIndexItemSchema]
    next_cursor: str | None = None


class PersonAdminListItemSchema(PersonListItemSchema):
    """Person row enriched with internal editorial audit information."""

    last_modified_at: datetime
    last_modified_by: PersonLastEditorSchema | None = None


class PersonAdminListResponseSchema(BaseModel):
    """Protected paginated list used by the editorial panel."""

    items: list[PersonAdminListItemSchema]
    total: int
    page: int
    per_page: int
    pages: int


class PersonVersionSchema(BaseModel):
    """Version record schema."""

    id: uuid.UUID
    person_id: uuid.UUID
    version_number: int
    snapshot: dict[str, Any]
    changed_by_id: uuid.UUID | None = None
    changed_at: datetime | None = None
    change_summary: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PersonVersionListResponseSchema(BaseModel):
    """Paginated version history response for the editorial panel."""

    items: list[PersonVersionSchema]
    total: int
    page: int
    per_page: int
    pages: int


class PersonRevisionSchema(BaseModel):
    """Isolated editorial revision snapshot."""

    id: uuid.UUID
    person_id: uuid.UUID
    revision_number: int
    status: PublicationRevisionStatus
    base_version: int
    base_revision_id: uuid.UUID | None = None
    payload: dict[str, Any]
    author_id: uuid.UUID | None = None
    change_summary: str | None = None
    version: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PersonRevisionHistoryItemSchema(BaseModel):
    """Minimal revision metadata for selecting a rollback source."""

    id: uuid.UUID
    revision_number: int
    change_summary: str | None = None
    created_at: datetime
    is_current: bool = False

    model_config = ConfigDict(from_attributes=True)
