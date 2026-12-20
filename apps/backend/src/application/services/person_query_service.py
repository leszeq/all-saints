"""Read-only person catalogue, search, and editorial metadata queries."""

from __future__ import annotations

import base64
import binascii
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, NamedTuple, cast

from sqlalchemy import Integer, Text, and_, case, func, or_, select, true
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, load_only, selectinload
from sqlalchemy.sql import Select
from sqlalchemy.sql.elements import ColumnElement

from src.domain.geography.models import ReligiousOrder
from src.domain.hagiography.models import (
    Era,
    EraPeriod,
    Gender,
    Occupation,
    Patronage,
    PatronageGroup,
    Person,
    PersonName,
    PersonOccupation,
    PersonOrder,
    PersonSlugRedirect,
    PersonSort,
    PersonTranslation,
    PersonType,
    PersonVersion,
    PublicationRevision,
    PublicationRevisionStatus,
    PublicationStatus,
)
from src.domain.hagiography.person_names import normalize_person_name
from src.domain.identity.models import AuditAction, AuditLog, User


@dataclass(frozen=True, slots=True)
class PublicIndexItem:
    """Minimal public record used by crawlers and sitemap generation."""

    id: uuid.UUID
    slug: str
    updated_at: datetime
    indexable: bool


@dataclass(frozen=True, slots=True)
class PublicIndexPage:
    """Cursor page for published public profile URLs."""

    items: list[PublicIndexItem]
    next_cursor: str | None


class PersonVersionsPage(NamedTuple):
    """Bounded version history for the editorial person view."""

    versions: list[PersonVersion]
    total: int
    page: int
    per_page: int


@dataclass(frozen=True, slots=True)
class PersonFacetCounts:
    """Counts for relational discovery facets over one public result set."""

    total: int
    orders: list[tuple[uuid.UUID, int]]
    occupations: list[tuple[uuid.UUID, int]]
    birth_countries: list[tuple[uuid.UUID, int]]
    death_countries: list[tuple[uuid.UUID, int]]
    nationalities: list[tuple[uuid.UUID, int]]


class PublicIndexCursorError(ValueError):
    """Raised when a public-index cursor is malformed."""


class SearchPolicy:
    """Keep public person search limits, boosts, and reason codes in one place."""

    MIN_QUERY_LENGTH = 2
    MAX_QUERY_LENGTH = 200

    @classmethod
    def normalize_query(cls, value: str | None) -> str | None:
        """Trim a query and reject terms too short to produce a useful ranking."""
        if value is None:
            return None
        term = value.strip()
        if len(term) < cls.MIN_QUERY_LENGTH:
            return None
        return term[: cls.MAX_QUERY_LENGTH]

    @staticmethod
    def _exact_match(person: Person, term: str) -> tuple[str, str] | None:
        """Return the reason and safe public label for an exact name match."""
        normalized_term = normalize_person_name(term)
        if normalize_person_name(person.canonical_name) == normalized_term:
            return "canonical_exact", person.canonical_name
        if (
            person.canonical_name_en
            and normalize_person_name(person.canonical_name_en) == normalized_term
        ):
            return "canonical_exact_en", person.canonical_name_en
        if person.latin_name and normalize_person_name(person.latin_name) == normalized_term:
            return "transliteration_exact", person.latin_name
        translation_match = next(
            (
                translation.canonical_name
                for translation in person.translations
                if translation.deleted_at is None
                and translation.canonical_name
                and normalize_person_name(translation.canonical_name) == normalized_term
            ),
            None,
        )
        if translation_match:
            return "translation_exact", translation_match
        alias = next(
            (
                alias
                for alias in person.aliases
                if getattr(alias, "deleted_at", None) is None
                and alias.normalized_value == normalized_term
            ),
            None,
        )
        if alias:
            return "alias_exact", alias.value
        return None

    @classmethod
    def reason_for_person(cls, person: Person, term: str) -> str:
        """Return a stable reason code suitable for a public search hit."""
        match = cls._exact_match(person, term)
        return match[0] if match else "fuzzy"

    @classmethod
    def match_for_person(cls, person: Person, term: str) -> str | None:
        """Return the public name that explains an exact search match."""
        match = cls._exact_match(person, term)
        return match[1] if match else None


def _encode_public_index_cursor(updated_at: datetime, person_id: uuid.UUID) -> str:
    timestamp = updated_at.astimezone(UTC).isoformat()
    payload = f"{timestamp}|{person_id}".encode()
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_public_index_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padding = "=" * (-len(cursor) % 4)
        timestamp, raw_person_id = (
            base64.urlsafe_b64decode(f"{cursor}{padding}").decode().split("|", maxsplit=1)
        )
        parsed_timestamp = datetime.fromisoformat(timestamp)
        if parsed_timestamp.tzinfo is None:
            parsed_timestamp = parsed_timestamp.replace(tzinfo=UTC)
        return parsed_timestamp, uuid.UUID(raw_person_id)
    except (ValueError, UnicodeError, binascii.Error) as exc:
        raise PublicIndexCursorError("Nieprawidłowy kursor indeksu publicznego") from exc


ERA_PERIOD_ERAS: dict[EraPeriod, tuple[Era, ...]] = {
    EraPeriod.EARLY_WITNESSES: (
        Era.APOSTOLIC,
        Era.EARLY_CHURCH,
        Era.LATE_ANTIQUITY,
    ),
    EraPeriod.MEDIEVAL: (Era.MEDIEVAL,),
    EraPeriod.RENEWAL: (Era.EARLY_MODERN,),
    EraPeriod.MODERN: (Era.MODERN, Era.CONTEMPORARY),
}

PATRONAGE_GROUP_TYPES: dict[PatronageGroup, tuple[str, ...]] = {
    PatronageGroup.HEALTH: ("illness", "healthcare"),
    PatronageGroup.FAMILY: ("family",),
    PatronageGroup.WORK: ("profession", "work"),
    PatronageGroup.TRAVEL: ("travel",),
}

# Keep catalogue reads narrow without changing the ``Person`` entity returned by
# the application service.  These are the fields consumed by the public and
# editorial list schemas, localization fallback, and search explanations.  A
# detail read still uses the complete entity projection in ``get_by_id_or_slug``.
PERSON_LIST_COLUMNS = (
    Person.id,
    Person.slug,
    Person.canonical_name,
    Person.canonical_name_en,
    Person.latin_name,
    Person.person_type,
    Person.status,
    Person.gender,
    Person.era,
    Person.birth_year,
    Person.death_year,
    Person.summary_pl,
    Person.summary_en,
    Person.biography_pl,
    Person.biography_en,
    Person.iconographic_attributes,
    Person.prayers,
    Person.liturgical_color,
    Person.is_featured,
    Person.created_at,
    Person.updated_at,
    Person.published_revision_id,
)

# Revision snapshots overlay scalar fields and the relation sections that have
# a stable public DTO. Sources and order memberships still resolve referenced
# records through their dedicated projection paths.
PUBLIC_REVISION_SCALAR_FIELDS = frozenset(
    {
        "person_type",
        "canonical_name",
        "canonical_name_en",
        "latin_name",
        "original_name",
        "surnames",
        "religious_name",
        "epithets",
        "gender",
        "era",
        "century",
        "birth_date",
        "birth_year",
        "death_date",
        "death_year",
        "birth_place_id",
        "death_place_id",
        "birth_country_id",
        "death_country_id",
        "nationality_id",
        "state_of_life_id",
        "summary_pl",
        "biography_pl",
        "summary_en",
        "biography_en",
        "iconographic_attributes",
        "prayers",
        "works",
        "liturgical_color",
        "is_featured",
        "external_ids",
    }
)


@dataclass(frozen=True)
class PublishedPersonProjection:
    """Read-only scalar overlay for a person selected by a published revision."""

    live: Person
    revision: PublicationRevision
    relation_overrides: dict[str, object] = field(default_factory=dict)

    def __getattr__(self, name: str) -> object:
        if name in self.relation_overrides:
            return self.relation_overrides[name]
        if name in PUBLIC_REVISION_SCALAR_FIELDS and name in self.revision.payload:
            return self.revision.payload[name]
        return getattr(self.live, name)


@dataclass(frozen=True, slots=True)
class _PublicOrderMembershipSnapshot:
    """Transient order membership reconstructed from a published revision."""

    entry_date: str | None
    exit_date: str | None
    is_founder: bool
    membership_type: str
    notes: str | None
    order: ReligiousOrder


@dataclass(frozen=True, slots=True)
class _PublicImageSnapshot:
    """Transient image DTO reconstructed from a published revision."""

    id: uuid.UUID
    url: str
    thumbnail_url: str | None
    title: str | None
    license: str
    photographer: str | None
    source_url: str | None
    is_primary: bool
    sort_order: int


@dataclass(frozen=True, slots=True)
class _PublicAliasSnapshot:
    """Transient alias DTO reconstructed from a published revision."""

    id: uuid.UUID
    value: str
    normalized_value: str
    language_code: str
    kind: str


@dataclass(frozen=True, slots=True)
class _PublicPatronageSnapshot:
    """Transient patronage DTO reconstructed from a published revision."""

    id: uuid.UUID
    patronage_type: str
    name_pl: str
    name_en: str | None
    description: str | None
    is_official: bool


@dataclass(frozen=True, slots=True)
class _PublicBeatificationSnapshot:
    """Transient beatification DTO reconstructed from a published revision."""

    id: uuid.UUID
    beatification_date: str | None
    beatification_year: int | None


@dataclass(frozen=True, slots=True)
class _PublicCanonizationSnapshot:
    """Transient canonization DTO reconstructed from a published revision."""

    id: uuid.UUID
    canonization_date: str | None
    canonization_year: int | None
    authority: str | None
    notes: str | None


def _public_person_projection(person: Person) -> Person:
    """Overlay a valid published revision while retaining legacy fallback."""
    revision = person.published_revision
    if revision is None:
        return person
    if revision.deleted_at is not None or revision.status != PublicationRevisionStatus.PUBLISHED.value:
        return person
    return cast(Person, PublishedPersonProjection(person, revision))


def public_revision_payload(person: Person) -> dict[str, Any] | None:
    """Return the selected revision payload for public relation projections."""
    if isinstance(person, PublishedPersonProjection):
        return person.revision.payload
    return None


def public_revision_number(person: Person) -> int | None:
    """Return the selected published revision number, or ``None`` for legacy."""
    if isinstance(person, PublishedPersonProjection):
        return person.revision.revision_number
    return None


def _revision_uuid(value: object) -> uuid.UUID | None:
    """Parse a revision relation identifier without trusting payload input."""
    if value is None:
        return None
    try:
        return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _enum_values(
    value: object | list[object] | tuple[object, ...] | set[object] | None,
) -> list[str]:
    """Normalize a single enum/query value or a multi-select value list."""
    if value is None:
        return []
    if isinstance(value, list | tuple | set):
        raw_values = value
    else:
        raw_values = (value,)
    return [
        item.value if hasattr(item, "value") else str(item)
        for item in raw_values
        if item is not None
    ]


def _person_catalogue_filters(
    *,
    person_type: PersonType | list[PersonType] | None = None,
    gender: Gender | list[Gender] | None = None,
    era: Era | list[Era] | None = None,
    period: EraPeriod | list[EraPeriod] | None = None,
    patronage: PatronageGroup | list[PatronageGroup] | None = None,
    country_id: uuid.UUID | None = None,
    birth_country_id: uuid.UUID | None = None,
    death_country_id: uuid.UUID | None = None,
    nationality_id: uuid.UUID | None = None,
    order_id: uuid.UUID | None = None,
    occupation_id: uuid.UUID | None = None,
    birth_year_from: int | None = None,
    birth_year_to: int | None = None,
    death_year_from: int | None = None,
    death_year_to: int | None = None,
    is_featured: bool | None = None,
) -> list[ColumnElement[bool]]:
    """Build the relational predicates shared by list and facet queries."""
    filters: list[ColumnElement[bool]] = []

    def revision_or_live(
        field_name: str,
        live_predicate: ColumnElement[bool],
        revision_predicate: ColumnElement[bool],
    ) -> ColumnElement[bool]:
        return or_(
            and_(~_published_revision_payload_has_field(field_name), live_predicate),
            revision_predicate,
        )

    person_type_values = _enum_values(person_type)
    if person_type_values:
        filters.append(
            revision_or_live(
                "person_type",
                Person.person_type.in_(person_type_values),
                _published_revision_text("person_type").in_(person_type_values),
            )
        )
    gender_values = _enum_values(gender)
    if gender_values:
        filters.append(
            revision_or_live(
                "gender",
                Person.gender.in_(gender_values),
                _published_revision_text("gender").in_(gender_values),
            )
        )
    period_values = _enum_values(period)
    era_values = _enum_values(era)
    if period_values:
        period_eras: set[str] = set()
        for period_value in period_values:
            period_eras.update(
                period_era.value for period_era in ERA_PERIOD_ERAS[EraPeriod(period_value)]
            )
        filters.append(
            revision_or_live(
                "era",
                Person.era.in_(sorted(period_eras)),
                _published_revision_text("era").in_(sorted(period_eras)),
            )
        )
    elif era_values:
        filters.append(
            revision_or_live(
                "era",
                Person.era.in_(era_values),
                _published_revision_text("era").in_(era_values),
            )
        )
    patronage_values = _enum_values(patronage)
    if patronage_values:
        patronage_types: set[str] = set()
        for patronage_value in patronage_values:
            patronage_types.update(PATRONAGE_GROUP_TYPES[PatronageGroup(patronage_value)])
        live_patronage_match = and_(
            ~_published_revision_payload_has_field("patronages"),
            Person.patronages.any(
                and_(
                    Patronage.deleted_at.is_(None),
                    Patronage.patronage_type.in_(sorted(patronage_types)),
                )
            ),
        )
        revision_patronage_match = Person.id.in_(
            _published_revision_relation_matches(
                "patronages",
                lambda item: [item["patronage_type"].astext.in_(sorted(patronage_types))],
            )
        )
        filters.append(
            or_(live_patronage_match, revision_patronage_match)
        )
    if country_id:
        filters.append(
            or_(
                revision_or_live(
                    "birth_country_id",
                    Person.birth_country_id == country_id,
                    _published_revision_text("birth_country_id") == str(country_id),
                ),
                revision_or_live(
                    "death_country_id",
                    Person.death_country_id == country_id,
                    _published_revision_text("death_country_id") == str(country_id),
                ),
            )
        )
    if birth_country_id:
        filters.append(
            revision_or_live(
                "birth_country_id",
                Person.birth_country_id == birth_country_id,
                _published_revision_text("birth_country_id") == str(birth_country_id),
            )
        )
    if death_country_id:
        filters.append(
            revision_or_live(
                "death_country_id",
                Person.death_country_id == death_country_id,
                _published_revision_text("death_country_id") == str(death_country_id),
            )
        )
    if nationality_id:
        filters.append(
            revision_or_live(
                "nationality_id",
                Person.nationality_id == nationality_id,
                _published_revision_text("nationality_id") == str(nationality_id),
            )
        )
    if order_id:
        live_order_match = and_(
            ~_published_revision_payload_has_field("orders"),
            Person.orders.any(
                and_(
                    PersonOrder.order_id == order_id,
                    PersonOrder.order.has(ReligiousOrder.deleted_at.is_(None)),
                )
            ),
        )
        revision_order_match = and_(
            select(ReligiousOrder.id)
            .where(
                ReligiousOrder.id == order_id,
                ReligiousOrder.deleted_at.is_(None),
            )
            .exists(),
            Person.id.in_(
                _published_revision_relation_matches(
                    "orders",
                    lambda item: [item["order_id"].astext == str(order_id)],
                )
            ),
        )
        filters.append(or_(live_order_match, revision_order_match))
    if occupation_id:
        filters.append(
            Person.occupations.any(
                and_(
                    PersonOccupation.occupation_id == occupation_id,
                    PersonOccupation.occupation.has(Occupation.deleted_at.is_(None)),
                )
            )
        )
    if birth_year_from is not None:
        filters.append(
            revision_or_live(
                "birth_year",
                Person.birth_year >= birth_year_from,
                _published_revision_text("birth_year").cast(Integer) >= birth_year_from,
            )
        )
    if birth_year_to is not None:
        filters.append(
            revision_or_live(
                "birth_year",
                Person.birth_year <= birth_year_to,
                _published_revision_text("birth_year").cast(Integer) <= birth_year_to,
            )
        )
    if death_year_from is not None:
        filters.append(
            revision_or_live(
                "death_year",
                Person.death_year >= death_year_from,
                _published_revision_text("death_year").cast(Integer) >= death_year_from,
            )
        )
    if death_year_to is not None:
        filters.append(
            revision_or_live(
                "death_year",
                Person.death_year <= death_year_to,
                _published_revision_text("death_year").cast(Integer) <= death_year_to,
            )
        )
    if is_featured is not None:
        filters.append(
            revision_or_live(
                "is_featured",
                Person.is_featured == is_featured,
                _published_revision_text("is_featured") == str(is_featured).lower(),
            )
        )
    return filters


def _published_revision_text(field_name: str) -> ColumnElement[str | None]:
    """Return one selected revision text field correlated to the current person."""
    return (
        select(PublicationRevision.payload[field_name].astext)
        .where(
            PublicationRevision.id == Person.published_revision_id,
            PublicationRevision.status == PublicationRevisionStatus.PUBLISHED.value,
            PublicationRevision.deleted_at.is_(None),
        )
        .correlate(Person)
        .scalar_subquery()
    )


def _published_revision_payload_has_field(field_name: str) -> ColumnElement[bool]:
    """Return whether the selected published revision owns one relation section."""
    return select(PublicationRevision.id).where(
        PublicationRevision.id == Person.published_revision_id,
        PublicationRevision.status == PublicationRevisionStatus.PUBLISHED.value,
        PublicationRevision.deleted_at.is_(None),
        PublicationRevision.payload.op("?")(field_name),
    ).correlate(Person).exists()


def _published_revision_relation_matches(
    field_name: str,
    predicate_factory: Callable[[ColumnElement[object]], Sequence[ColumnElement[bool]]],
) -> Select:
    """Return person IDs whose selected revision relation item matches predicates."""
    items = (
        func.jsonb_array_elements(PublicationRevision.payload[field_name])
        .table_valued("value")
        .alias(f"revision_{field_name}_items")
    )
    item_json = items.c.value.cast(JSONB)
    return (
        select(PublicationRevision.person_id)
        .select_from(PublicationRevision)
        .join(Person, Person.published_revision_id == PublicationRevision.id)
        .join(items, true())
        .where(
            PublicationRevision.status == PublicationRevisionStatus.PUBLISHED.value,
            PublicationRevision.deleted_at.is_(None),
            *predicate_factory(item_json),
        )
    )


def _person_search_predicate(
    term: str,
    *,
    person_visibility: Sequence[ColumnElement[bool]] = (),
) -> ColumnElement[bool]:
    """Build an indexed person-ID predicate for the public search query."""
    like_term = f"%{term}%"
    normalized_term = normalize_person_name(term)
    text_query = func.websearch_to_tsquery("simple", func.unaccent(term))
    revision_canonical_name = _published_revision_text("canonical_name")
    revision_canonical_name_en = _published_revision_text("canonical_name_en")
    revision_latin_name = _published_revision_text("latin_name")
    person_matches = select(Person.id).where(
        *person_visibility,
        or_(
            Person.search_vector.op("@@")(text_query),
            Person.canonical_name.ilike(like_term),
            Person.canonical_name_en.ilike(like_term),
            Person.latin_name.ilike(like_term),
            Person.canonical_name.op("%")(term),
            Person.canonical_name_en.op("%")(term),
            Person.latin_name.op("%")(term),
            revision_canonical_name.ilike(like_term),
            revision_canonical_name_en.ilike(like_term),
            revision_latin_name.ilike(like_term),
            revision_canonical_name.op("%")(term),
            revision_canonical_name_en.op("%")(term),
            revision_latin_name.op("%")(term),
        )
    )
    live_alias_matches = select(Person.id).join(
        PersonName,
        PersonName.person_id == Person.id,
    ).where(
        PersonName.deleted_at.is_(None),
        ~_published_revision_payload_has_field("aliases"),
        or_(
            PersonName.normalized_value == normalized_term,
            PersonName.value.ilike(like_term),
            PersonName.value.op("%")(term),
        ),
    )
    revision_alias_matches = _published_revision_relation_matches(
        "aliases",
        lambda item: [
            or_(
                item["normalized_value"].astext == normalized_term,
                item["value"].astext.ilike(like_term),
                item["value"].astext.op("%")(term),
            )
        ],
    )
    translation_matches = select(PersonTranslation.person_id).where(
        PersonTranslation.deleted_at.is_(None),
        or_(
            PersonTranslation.search_vector.op("@@")(text_query),
            PersonTranslation.canonical_name.ilike(like_term),
            PersonTranslation.canonical_name.op("%")(term),
        ),
    )
    live_patronage_matches = select(Person.id).join(
        Patronage,
        Patronage.person_id == Person.id,
    ).where(
        Patronage.deleted_at.is_(None),
        ~_published_revision_payload_has_field("patronages"),
        or_(
            Patronage.name_pl.ilike(like_term),
            Patronage.name_en.ilike(like_term),
            Patronage.description.ilike(like_term),
            Patronage.patronage_type.ilike(like_term),
        ),
    )
    revision_patronage_matches = _published_revision_relation_matches(
        "patronages",
        lambda item: [
            or_(
                item["name_pl"].astext.ilike(like_term),
                item["name_en"].astext.ilike(like_term),
                item["description"].astext.ilike(like_term),
                item["patronage_type"].astext.ilike(like_term),
            )
        ],
    )
    matching_person_ids = person_matches.union(
        live_alias_matches,
        revision_alias_matches,
        translation_matches,
        live_patronage_matches,
        revision_patronage_matches,
    )
    return Person.id.in_(matching_person_ids)


class PersonQueryService:
    """Serve person reads without exposing mutation responsibilities."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_publication_decided_at(self, person: Person) -> datetime | None:
        """Return the audit timestamp for the publication decision backing this profile.

        Revision-based profiles use the audit event for the currently selected
        published revision. Legacy profiles fall back to their person-level
        publication event. A missing event stays ``None``; publication status
        alone is never treated as an audited publication timestamp.
        """
        if person.published_revision_id is not None:
            resource_type = "person_revisions"
            resource_id = person.published_revision_id
        else:
            resource_type = "persons"
            resource_id = person.id

        return cast(
            datetime | None,
            await self.db.scalar(
                select(func.max(AuditLog.created_at)).where(
                    AuditLog.action == AuditAction.PUBLISH.value,
                    AuditLog.resource_type == resource_type,
                    AuditLog.resource_id == resource_id,
                )
            ),
        )

    @staticmethod
    def _apply_public_relation_projection(projected: PublishedPersonProjection) -> None:
        """Overlay typed relations when the selected snapshot has complete DTOs."""
        payload = projected.revision.payload

        raw_aliases = payload.get("aliases")
        if isinstance(raw_aliases, list):
            aliases: list[_PublicAliasSnapshot] = []
            valid = True
            for item in raw_aliases:
                if not isinstance(item, dict):
                    valid = False
                    break
                alias_id = _revision_uuid(item.get("id"))
                value = item.get("value")
                language_code = item.get("language_code", "pl")
                kind = item.get("kind", "alias")
                if (
                    alias_id is None
                    or not isinstance(value, str)
                    or not isinstance(language_code, str)
                    or not isinstance(kind, str)
                ):
                    valid = False
                    break
                normalized_value = item.get("normalized_value")
                aliases.append(
                    _PublicAliasSnapshot(
                        id=alias_id,
                        value=value,
                        normalized_value=(
                            normalized_value
                            if isinstance(normalized_value, str) and normalized_value
                            else normalize_person_name(value)
                        ),
                        language_code=language_code,
                        kind=kind,
                    )
                )
            if valid:
                projected.relation_overrides["aliases"] = aliases

        raw_patronages = payload.get("patronages")
        if isinstance(raw_patronages, list):
            patronages: list[_PublicPatronageSnapshot] = []
            valid = True
            for item in raw_patronages:
                if not isinstance(item, dict):
                    valid = False
                    break
                patronage_id = _revision_uuid(item.get("id"))
                patronage_type = item.get("patronage_type")
                name_pl = item.get("name_pl")
                name_en = item.get("name_en")
                description = item.get("description")
                if (
                    patronage_id is None
                    or not isinstance(patronage_type, str)
                    or not isinstance(name_pl, str)
                    or (name_en is not None and not isinstance(name_en, str))
                    or (description is not None and not isinstance(description, str))
                ):
                    valid = False
                    break
                patronages.append(
                    _PublicPatronageSnapshot(
                        id=patronage_id,
                        patronage_type=patronage_type,
                        name_pl=name_pl,
                        name_en=name_en,
                        description=description,
                        is_official=bool(item.get("is_official", False)),
                    )
                )
            if valid:
                projected.relation_overrides["patronages"] = patronages

        for field_name, id_field, date_field, year_field, dto_type in (
            (
                "beatification",
                "id",
                "beatification_date",
                "beatification_year",
                _PublicBeatificationSnapshot,
            ),
            (
                "canonization",
                "id",
                "canonization_date",
                "canonization_year",
                _PublicCanonizationSnapshot,
            ),
        ):
            if field_name not in payload:
                continue
            raw_recognition = payload[field_name]
            if raw_recognition is None:
                projected.relation_overrides[field_name] = None
                continue
            if not isinstance(raw_recognition, dict):
                continue
            recognition_id = _revision_uuid(raw_recognition.get(id_field))
            recognition_date = raw_recognition.get(date_field)
            recognition_year = raw_recognition.get(year_field)
            recognition_authority = raw_recognition.get("authority")
            recognition_notes = raw_recognition.get("notes")
            if (
                recognition_id is None
                or (recognition_date is not None and not isinstance(recognition_date, str))
                or (recognition_year is not None and not isinstance(recognition_year, int))
                or (
                    field_name == "canonization"
                    and recognition_authority is not None
                    and not isinstance(recognition_authority, str)
                )
                or (
                    field_name == "canonization"
                    and recognition_notes is not None
                    and not isinstance(recognition_notes, str)
                )
            ):
                continue
            values: dict[str, object] = {
                "id": recognition_id,
                date_field: recognition_date,
                year_field: recognition_year,
            }
            if field_name == "canonization":
                values.update(authority=recognition_authority, notes=recognition_notes)
            projected.relation_overrides[field_name] = dto_type(**values)

    @staticmethod
    def _apply_public_image_projection(projected: PublishedPersonProjection) -> None:
        """Overlay image DTOs and the selected avatar without touching the ORM session."""
        raw_images = projected.revision.payload.get("images")
        if not isinstance(raw_images, list):
            return
        images: list[_PublicImageSnapshot] = []
        for item in raw_images:
            if not isinstance(item, dict):
                continue
            image_id = _revision_uuid(item.get("id"))
            url = item.get("url")
            if image_id is None or not isinstance(url, str) or not url:
                continue
            images.append(
                _PublicImageSnapshot(
                    id=image_id,
                    url=url,
                    thumbnail_url=item.get("thumbnail_url"),
                    title=item.get("title"),
                    license=str(item.get("license") or "unknown"),
                    photographer=item.get("photographer"),
                    source_url=item.get("source_url"),
                    is_primary=bool(item.get("is_primary", False)),
                    sort_order=int(item.get("sort_order") or 0),
                )
            )
        projected.relation_overrides["images"] = images
        active_primary = [image for image in images if image.is_primary]
        projected.relation_overrides["avatar"] = min(
            active_primary,
            key=lambda image: (image.sort_order, str(image.id)),
            default=None,
        )

    async def _public_detail_projection(self, person: Person) -> Person:
        """Hydrate relation overlays that are present in a selected revision."""
        projected = _public_person_projection(person)
        if not isinstance(projected, PublishedPersonProjection):
            return projected

        self._apply_public_relation_projection(projected)
        self._apply_public_image_projection(projected)

        raw_orders = projected.revision.payload.get("orders")
        if not isinstance(raw_orders, list):
            return projected

        snapshots = [item for item in raw_orders if isinstance(item, dict)]
        order_ids = {
            order_id
            for item in snapshots
            if (order_id := _revision_uuid(item.get("order_id"))) is not None
        }
        orders = {
            order.id: order
            for order in (
                await self.db.scalars(
                    select(ReligiousOrder).where(
                        ReligiousOrder.id.in_(order_ids),
                        ReligiousOrder.deleted_at.is_(None),
                    )
                )
            ).all()
        }
        projected_orders: list[_PublicOrderMembershipSnapshot] = []
        for item in snapshots:
            order_id = _revision_uuid(item.get("order_id"))
            order = orders.get(order_id)
            if order_id is None or order is None:
                continue
            projected_membership = _PublicOrderMembershipSnapshot(
                entry_date=item.get("entry_date"),
                exit_date=item.get("exit_date"),
                is_founder=bool(item.get("is_founder", False)),
                membership_type=str(item.get("membership_type") or "member"),
                notes=item.get("notes"),
                order=order,
            )
            projected_orders.append(projected_membership)
        projected.relation_overrides["orders"] = projected_orders
        return projected

    async def get_by_id_or_slug(
        self,
        identifier: str,
        *,
        published_only: bool = False,
        include_translations: bool = False,
    ) -> Person | None:
        """Fetch a person by UUID or slug, optionally limiting access to public records."""
        load_options = [
            selectinload(Person.images),
            selectinload(Person.aliases),
            selectinload(Person.state_of_life),
            selectinload(Person.patronages),
            selectinload(Person.orders).selectinload(PersonOrder.order),
            selectinload(Person.beatification),
            selectinload(Person.canonization),
            selectinload(Person.published_revision),
        ]
        if include_translations:
            load_options.append(selectinload(Person.translations))
        statement = (
            select(Person)
            .options(*load_options)
            .execution_options(populate_existing=True)
            .where(Person.deleted_at.is_(None))
        )
        if published_only:
            statement = statement.where(Person.status == PublicationStatus.PUBLISHED.value)
        try:
            person_id = uuid.UUID(identifier)
            statement = statement.where(Person.id == person_id)
        except ValueError:
            statement = statement.where(Person.slug == identifier)

        result = await self.db.execute(statement)
        person = result.scalar_one_or_none()
        if not published_only or person is None:
            return person
        return await self._public_detail_projection(person)

    async def get_public_slug_redirect(self, old_slug: str) -> Person | None:
        """Resolve a historical slug only when its target is still public."""
        result = await self.db.execute(
            select(Person)
            .join(PersonSlugRedirect, PersonSlugRedirect.person_id == Person.id)
            .where(
                PersonSlugRedirect.old_slug == old_slug,
                Person.status == PublicationStatus.PUBLISHED.value,
                Person.deleted_at.is_(None),
            )
        )
        return result.scalar_one_or_none()

    async def list_public_index(
        self,
        *,
        cursor: str | None = None,
        limit: int = 100,
    ) -> PublicIndexPage:
        """Return published URL metadata and its sitemap content eligibility.

        A profile is eligible for sitemap inclusion when it has a non-blank
        summary or biography in a core locale or active translation. There is
        no arbitrary character threshold: editorial value remains a review
        decision, while this gate removes empty/thin placeholder pages.
        """
        if not 1 <= limit <= 500:
            raise ValueError("Limit indeksu publicznego musi mieścić się w zakresie 1–500")

        def has_text(column: InstrumentedAttribute[str | None]) -> ColumnElement[bool]:
            without_whitespace = func.regexp_replace(column, "[[:space:]]", "", "g")
            return and_(column.is_not(None), func.length(without_whitespace) > 0)

        has_active_translation = Person.translations.any(
            and_(
                PersonTranslation.deleted_at.is_(None),
                or_(
                    has_text(PersonTranslation.summary),
                    has_text(PersonTranslation.biography),
                ),
            )
        )
        indexable = or_(
            has_text(Person.summary_pl),
            has_text(Person.biography_pl),
            has_text(Person.summary_en),
            has_text(Person.biography_en),
            has_active_translation,
        )
        query = select(Person.id, Person.slug, Person.updated_at, indexable.label("indexable")).where(
            Person.status == PublicationStatus.PUBLISHED.value,
            Person.deleted_at.is_(None),
        )
        if cursor:
            updated_at, person_id = _decode_public_index_cursor(cursor)
            query = query.where(
                or_(
                    Person.updated_at < updated_at,
                    and_(Person.updated_at == updated_at, Person.id < person_id),
                )
            )
        query = query.order_by(Person.updated_at.desc(), Person.id.desc()).limit(limit + 1)
        rows = list((await self.db.execute(query)).all())
        has_more = len(rows) > limit
        rows = rows[:limit]
        items = [
            PublicIndexItem(id=person_id, slug=slug, updated_at=updated_at, indexable=indexable)
            for person_id, slug, updated_at, indexable in rows
        ]
        next_cursor = (
            _encode_public_index_cursor(items[-1].updated_at, items[-1].id) if has_more else None
        )
        return PublicIndexPage(items=items, next_cursor=next_cursor)

    async def list_persons(
        self,
        page: int = 1,
        per_page: int = 20,
        search: str | None = None,
        person_type: PersonType | list[PersonType] | None = None,
        status: PublicationStatus | None = None,
        gender: Gender | list[Gender] | None = None,
        era: Era | list[Era] | None = None,
        period: EraPeriod | list[EraPeriod] | None = None,
        patronage: PatronageGroup | list[PatronageGroup] | None = None,
        country_id: uuid.UUID | None = None,
        birth_country_id: uuid.UUID | None = None,
        death_country_id: uuid.UUID | None = None,
        nationality_id: uuid.UUID | None = None,
        order_id: uuid.UUID | None = None,
        occupation_id: uuid.UUID | None = None,
        birth_year_from: int | None = None,
        birth_year_to: int | None = None,
        death_year_from: int | None = None,
        death_year_to: int | None = None,
        is_featured: bool | None = None,
        published_only: bool = False,
        sort: PersonSort = PersonSort.NAME_ASC,
        include_translations: bool = False,
    ) -> tuple[list[Person], int]:
        """List persons with full-text search, filtering, and pagination."""
        load_options = [
            load_only(*PERSON_LIST_COLUMNS),
            selectinload(Person.images),
            selectinload(Person.patronages),
            selectinload(Person.published_revision),
        ]
        search_term = SearchPolicy.normalize_query(search)
        if search_term:
            load_options.append(selectinload(Person.aliases))
        if include_translations or search_term:
            load_options.append(selectinload(Person.translations))
        query = select(Person).options(*load_options).where(Person.deleted_at.is_(None))

        if published_only:
            query = query.where(Person.status == PublicationStatus.PUBLISHED.value)
        if status and not published_only:
            query = query.where(Person.status == status.value)
        query = query.where(
            *_person_catalogue_filters(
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
        )

        search_score = None
        if search_term:
            term = search_term
            normalized_term = normalize_person_name(term)
            text_query = func.websearch_to_tsquery("simple", func.unaccent(term))
            revision_canonical_name = _published_revision_text("canonical_name")
            revision_canonical_name_en = _published_revision_text("canonical_name_en")
            revision_latin_name = _published_revision_text("latin_name")
            full_text_rank = func.coalesce(
                func.ts_rank_cd(Person.search_vector, text_query),
                0.0,
            )
            translation_full_text_rank = (
                select(func.max(func.ts_rank_cd(PersonTranslation.search_vector, text_query)))
                .where(
                    PersonTranslation.person_id == Person.id,
                    PersonTranslation.deleted_at.is_(None),
                    PersonTranslation.search_vector.op("@@")(text_query),
                )
                .correlate(Person)
                .scalar_subquery()
            )
            alias_similarity = (
                select(func.max(func.similarity(PersonName.value, term)))
                .where(
                    PersonName.person_id == Person.id,
                    PersonName.deleted_at.is_(None),
                )
                .correlate(Person)
                .scalar_subquery()
            )
            revision_alias_items = (
                func.jsonb_array_elements(PublicationRevision.payload["aliases"])
                .table_valued("value")
                .alias("revision_alias_rank_items")
            )
            revision_alias_value = revision_alias_items.c.value.cast(JSONB)["value"].astext
            revision_alias_similarity = (
                select(func.max(func.similarity(revision_alias_value, term)))
                .select_from(PublicationRevision)
                .join(revision_alias_items, true())
                .where(
                    PublicationRevision.id == Person.published_revision_id,
                    PublicationRevision.status == PublicationRevisionStatus.PUBLISHED.value,
                    PublicationRevision.deleted_at.is_(None),
                )
                .correlate(Person)
                .scalar_subquery()
            )
            revision_alias_exact = (
                select(PublicationRevision.id)
                .select_from(PublicationRevision)
                .join(revision_alias_items, true())
                .where(
                    PublicationRevision.id == Person.published_revision_id,
                    PublicationRevision.status == PublicationRevisionStatus.PUBLISHED.value,
                    PublicationRevision.deleted_at.is_(None),
                    revision_alias_items.c.value.cast(JSONB)["normalized_value"].astext
                    == normalized_term,
                )
                .correlate(Person)
                .exists()
            )
            translation_similarity = (
                select(
                    func.max(
                        func.similarity(
                            func.coalesce(PersonTranslation.canonical_name, ""),
                            term,
                        )
                    )
                )
                .where(
                    PersonTranslation.person_id == Person.id,
                    PersonTranslation.deleted_at.is_(None),
                )
                .correlate(Person)
                .scalar_subquery()
            )
            fuzzy_rank = func.greatest(
                func.similarity(Person.canonical_name, term),
                func.similarity(func.coalesce(Person.canonical_name_en, ""), term),
                func.similarity(func.coalesce(Person.latin_name, ""), term),
                func.similarity(func.coalesce(revision_canonical_name, ""), term),
                func.similarity(func.coalesce(revision_canonical_name_en, ""), term),
                func.similarity(func.coalesce(revision_latin_name, ""), term),
                func.coalesce(alias_similarity, 0.0),
                func.coalesce(revision_alias_similarity, 0.0),
                func.coalesce(translation_similarity, 0.0),
            )
            search_score = func.greatest(
                full_text_rank,
                func.coalesce(translation_full_text_rank, 0.0),
            ) + (fuzzy_rank * 0.25)
            search_score = (
                search_score
                + case(
                    (
                        func.lower(func.unaccent(Person.canonical_name)) == normalized_term,
                        10.0,
                    ),
                    else_=0.0,
                )
                + case(
                    (
                        func.lower(func.unaccent(func.coalesce(Person.canonical_name_en, "")))
                        == normalized_term,
                        8.0,
                    ),
                    else_=0.0,
                )
                + case(
                    (
                        func.lower(func.unaccent(func.coalesce(Person.latin_name, "")))
                        == normalized_term,
                        7.0,
                    ),
                    else_=0.0,
                )
                + case(
                    (
                        func.lower(func.unaccent(func.coalesce(revision_canonical_name, "")))
                        == normalized_term,
                        10.0,
                    ),
                    else_=0.0,
                )
                + case(
                    (
                        func.lower(func.unaccent(func.coalesce(revision_canonical_name_en, "")))
                        == normalized_term,
                        8.0,
                    ),
                    else_=0.0,
                )
                + case(
                    (
                        func.lower(func.unaccent(func.coalesce(revision_latin_name, "")))
                        == normalized_term,
                        7.0,
                    ),
                    else_=0.0,
                )
                + case(
                    (
                        or_(
                            revision_alias_exact,
                            and_(
                                ~_published_revision_payload_has_field("aliases"),
                                Person.aliases.any(
                                    and_(
                                        PersonName.deleted_at.is_(None),
                                        PersonName.normalized_value == normalized_term,
                                    )
                                ),
                            ),
                        ),
                        8.0,
                    ),
                    else_=0.0,
                )
            )
            visibility: list[ColumnElement[bool]] = [Person.deleted_at.is_(None)]
            if published_only:
                visibility.append(Person.status == PublicationStatus.PUBLISHED.value)
            elif status:
                visibility.append(Person.status == status.value)
            query = query.where(_person_search_predicate(term, person_visibility=visibility))

        count_statement = select(func.count()).select_from(query.subquery())
        total = int((await self.db.execute(count_statement)).scalar_one())

        if search_score is not None:
            query = query.order_by(
                search_score.desc(), Person.canonical_name.asc(), Person.id.asc()
            )
        elif sort == PersonSort.UPDATED_DESC:
            query = query.order_by(
                Person.updated_at.desc(), Person.canonical_name.asc(), Person.id.asc()
            )
        else:
            query = query.order_by(Person.canonical_name.asc(), Person.id.asc())
        query = query.offset((page - 1) * per_page).limit(per_page)
        result = await self.db.execute(query)
        persons = list(result.scalars().all())
        if published_only:
            projected_persons = []
            for person in persons:
                projected = _public_person_projection(person)
                if isinstance(projected, PublishedPersonProjection):
                    self._apply_public_relation_projection(projected)
                    self._apply_public_image_projection(projected)
                projected_persons.append(projected)
            persons = projected_persons
        if search_term:
            for person in persons:
                object.__setattr__(
                    person,
                    "search_reason",
                    SearchPolicy.reason_for_person(person, search_term),
                )
                object.__setattr__(
                    person,
                    "search_match",
                    SearchPolicy.match_for_person(person, search_term),
                )
        return persons, total

    async def list_person_facets(
        self,
        *,
        search: str | None = None,
        person_type: PersonType | list[PersonType] | None = None,
        gender: Gender | list[Gender] | None = None,
        era: Era | list[Era] | None = None,
        period: EraPeriod | list[EraPeriod] | None = None,
        patronage: PatronageGroup | list[PatronageGroup] | None = None,
        country_id: uuid.UUID | None = None,
        birth_country_id: uuid.UUID | None = None,
        death_country_id: uuid.UUID | None = None,
        nationality_id: uuid.UUID | None = None,
        order_id: uuid.UUID | None = None,
        occupation_id: uuid.UUID | None = None,
        birth_year_from: int | None = None,
        birth_year_to: int | None = None,
        death_year_from: int | None = None,
        death_year_to: int | None = None,
        is_featured: bool | None = None,
    ) -> PersonFacetCounts:
        """Count relational facets using the same public visibility boundary as the catalogue."""
        query = select(Person.id).where(
            Person.deleted_at.is_(None),
            Person.status == PublicationStatus.PUBLISHED.value,
        )
        query = query.where(
            *_person_catalogue_filters(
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
        )
        search_term = SearchPolicy.normalize_query(search)
        if search_term:
            query = query.where(
                _person_search_predicate(
                    search_term,
                    person_visibility=(
                        Person.deleted_at.is_(None),
                        Person.status == PublicationStatus.PUBLISHED.value,
                    ),
                )
            )

        selected = query.subquery()
        person_ids = select(selected.c.id)
        total = int(
            (await self.db.execute(select(func.count()).select_from(selected))).scalar_one()
        )

        live_order_rows = (
            await self.db.execute(
                select(
                    PersonOrder.order_id,
                    func.count(func.distinct(PersonOrder.person_id)),
                )
                .join(Person, Person.id == PersonOrder.person_id)
                .join(ReligiousOrder, ReligiousOrder.id == PersonOrder.order_id)
                .where(
                    PersonOrder.person_id.in_(person_ids),
                    ~_published_revision_payload_has_field("orders"),
                    ReligiousOrder.deleted_at.is_(None),
                )
                .group_by(PersonOrder.order_id)
            )
        ).all()
        revision_order_items = (
            func.jsonb_array_elements(PublicationRevision.payload["orders"])
            .table_valued("value")
            .alias("facet_revision_order_items")
        )
        revision_order_id = revision_order_items.c.value.cast(JSONB)["order_id"].astext.cast(
            PGUUID
        )
        revision_order_rows = (
            await self.db.execute(
                select(
                    revision_order_id,
                    func.count(func.distinct(PublicationRevision.person_id)),
                )
                .select_from(PublicationRevision)
                .join(Person, Person.published_revision_id == PublicationRevision.id)
                .join(revision_order_items, true())
                .join(ReligiousOrder, ReligiousOrder.id == revision_order_id)
                .where(
                    Person.id.in_(person_ids),
                    PublicationRevision.status == PublicationRevisionStatus.PUBLISHED.value,
                    PublicationRevision.deleted_at.is_(None),
                    ReligiousOrder.deleted_at.is_(None),
                )
                .group_by(revision_order_id)
            )
        ).all()
        order_counts: dict[uuid.UUID, int] = {}
        for facet_id, count in [*live_order_rows, *revision_order_rows]:
            order_counts[facet_id] = order_counts.get(facet_id, 0) + int(count)
        order_rows = sorted(order_counts.items(), key=lambda row: (-row[1], str(row[0])))
        occupation_rows = (
            await self.db.execute(
                select(
                    PersonOccupation.occupation_id,
                    func.count(func.distinct(PersonOccupation.person_id)),
                )
                .join(Occupation, Occupation.id == PersonOccupation.occupation_id)
                .where(
                    PersonOccupation.person_id.in_(person_ids),
                    Occupation.deleted_at.is_(None),
                )
                .group_by(PersonOccupation.occupation_id)
                .order_by(func.count(func.distinct(PersonOccupation.person_id)).desc())
            )
        ).all()

        async def country_counts(
            column: InstrumentedAttribute[uuid.UUID | None],
            field_name: str,
        ) -> list[tuple[uuid.UUID, int]]:
            public_value = case(
                (
                    _published_revision_payload_has_field(field_name),
                    _published_revision_text(field_name),
                ),
                else_=sql_cast(column, Text),
            )
            rows = (
                await self.db.execute(
                    select(sql_cast(public_value, PGUUID), func.count())
                    .where(selected.c.id == Person.id)
                    .where(public_value.is_not(None))
                    .group_by(public_value)
                    .order_by(func.count().desc())
                )
            ).all()
            return [
                (country_id, int(count)) for country_id, count in rows if country_id is not None
            ]

        birth_country_rows = await country_counts(Person.birth_country_id, "birth_country_id")
        death_country_rows = await country_counts(Person.death_country_id, "death_country_id")
        nationality_rows = await country_counts(Person.nationality_id, "nationality_id")
        return PersonFacetCounts(
            total=total,
            orders=[(facet_id, int(count)) for facet_id, count in order_rows],
            occupations=[(facet_id, int(count)) for facet_id, count in occupation_rows],
            birth_countries=birth_country_rows,
            death_countries=death_country_rows,
            nationalities=nationality_rows,
        )

    async def get_last_editors(
        self,
        person_ids: list[uuid.UUID],
    ) -> dict[uuid.UUID, User]:
        """Return the user responsible for the latest version of each person."""
        if not person_ids:
            return {}

        ranked_versions = (
            select(
                PersonVersion.person_id.label("person_id"),
                PersonVersion.changed_by_id.label("changed_by_id"),
                func.row_number()
                .over(
                    partition_by=PersonVersion.person_id,
                    order_by=PersonVersion.version_number.desc(),
                )
                .label("position"),
            )
            .where(PersonVersion.person_id.in_(person_ids))
            .subquery()
        )
        result = await self.db.execute(
            select(ranked_versions.c.person_id, User)
            .join(User, User.id == ranked_versions.c.changed_by_id)
            .where(ranked_versions.c.position == 1)
        )
        rows = cast(Sequence[tuple[uuid.UUID, User]], result.all())
        return dict(rows)

    async def get_person_versions_page(
        self,
        person_id: uuid.UUID,
        *,
        page: int = 1,
        per_page: int = 20,
    ) -> PersonVersionsPage:
        """Fetch one bounded page of version history for a person."""
        if page < 1:
            raise ValueError("Numer strony musi być większy lub równy 1")
        if per_page < 1:
            raise ValueError("Rozmiar strony musi być większy lub równy 1")

        total = int(
            await self.db.scalar(
                select(func.count())
                .select_from(PersonVersion)
                .where(PersonVersion.person_id == person_id)
            )
            or 0
        )
        pages = max(1, -(-total // per_page))
        page = min(page, pages)
        statement = (
            select(PersonVersion)
            .where(PersonVersion.person_id == person_id)
            .order_by(PersonVersion.version_number.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
        )
        result = await self.db.execute(statement)
        return PersonVersionsPage(list(result.scalars().all()), total, page, per_page)

    async def get_person_versions(self, person_id: uuid.UUID) -> list[PersonVersion]:
        """Fetch the complete version history for internal compatibility callers."""
        result = await self.db.execute(
            select(PersonVersion)
            .where(PersonVersion.person_id == person_id)
            .order_by(PersonVersion.version_number.desc())
        )
        return list(result.scalars().all())
