"""
Hagiography domain models – the core of the system.

Covers: Person (Saint/Blessed/ServantOfGod/Venerable/Candidate),
        Canonization, Beatification, Miracle, Patronage,
        PersonVersion (audit snapshots), PersonRelationship,
        Pope (as a special person subtype).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.domain.base import Base, BaseModel

if TYPE_CHECKING:
    from src.domain.geography.models import Country, Place, ReligiousOrder
    from src.domain.hagiography.embedding_model import PersonEmbedding
    from src.domain.sources.models import Image


# ==============================================================================
# ENUMS
# ==============================================================================


class PersonType(StrEnum):
    """Canonical status in the Church's hagiographic catalogue."""

    SAINT = "saint"  # Kanonizowany
    BLESSED = "blessed"  # Błogosławiony
    VENERABLE = "venerable"  # Czcigodny
    SERVANT_OF_GOD = "servant_of_god"  # Sługa Boży
    CANDIDATE = "candidate"  # Wewnętrzny kandydat redakcyjny, przed otwarciem causa


class Gender(StrEnum):
    """Biological sex of the person."""

    MALE = "male"
    FEMALE = "female"
    UNKNOWN = "unknown"


class PersonNameKind(StrEnum):
    """Editorial meaning of an alternative person name."""

    BIRTH_NAME = "birth_name"
    RELIGIOUS_NAME = "religious_name"
    ALIAS = "alias"
    ABBREVIATION = "abbreviation"
    TRANSLITERATION = "transliteration"


class PublicationStatus(StrEnum):
    """Content lifecycle state."""

    DRAFT = "draft"
    REVIEW = "review"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class PatronageConceptStatus(StrEnum):
    """Editorial state of a canonical patronage concept."""

    DRAFT = "draft"
    REVIEW = "review"
    APPROVED = "approved"
    REJECTED = "rejected"


class PublicationRevisionStatus(StrEnum):
    """Lifecycle state of an isolated person-content revision."""

    DRAFT = "draft"
    REVIEW = "review"
    PUBLISHED = "published"
    REJECTED = "rejected"


class ConceptAliasKind(StrEnum):
    """Editorial meaning of a concept alias."""

    OFFICIAL = "official"
    COMMON = "common"
    HISTORICAL = "historical"
    LOCAL = "local"


class ConceptAssignmentStatus(StrEnum):
    """Review state of one person-to-concept assignment."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class PersonSort(StrEnum):
    """Supported ordering modes for public person listings."""

    NAME_ASC = "name_asc"
    UPDATED_DESC = "updated_desc"


class LiturgicalColor(StrEnum):
    """Liturgical colour for the feast day."""

    WHITE = "white"  # Biały
    RED = "red"  # Czerwony
    GREEN = "green"  # Zielony
    VIOLET = "violet"  # Fioletowy
    ROSE = "rose"  # Różowy
    BLACK = "black"  # Czarny (rare)
    GOLD = "gold"  # Złoty


class Era(StrEnum):
    """Historical epoch."""

    APOSTOLIC = "apostolic"  # I w.
    EARLY_CHURCH = "early_church"  # II–V w.
    LATE_ANTIQUITY = "late_antiquity"  # V–VII w.
    MEDIEVAL = "medieval"  # VIII–XV w.
    EARLY_MODERN = "early_modern"  # XVI–XVIII w.
    MODERN = "modern"  # XIX–XX w.
    CONTEMPORARY = "contemporary"  # XXI w.
    UNKNOWN = "unknown"


class EraPeriod(StrEnum):
    """Public timeline groups spanning one or more historical eras."""

    EARLY_WITNESSES = "early_witnesses"  # I–V w.
    MEDIEVAL = "medieval"  # VI–XV w.
    RENEWAL = "renewal"  # XVI–XVIII w.
    MODERN = "modern"  # XIX–XXI w.


class PatronageGroup(StrEnum):
    """Public discovery groups backed by structured patronage records."""

    HEALTH = "health"
    FAMILY = "family"
    WORK = "work"
    TRAVEL = "travel"


class MiracleStatus(StrEnum):
    """Vatican recognition status of a miracle."""

    REPORTED = "reported"
    UNDER_INVESTIGATION = "under_investigation"
    APPROVED = "approved"
    REJECTED = "rejected"


class RelationshipType(StrEnum):
    """Type of relationship between two persons."""

    SPIRITUAL_DIRECTOR = "spiritual_director"
    DISCIPLE = "disciple"
    FELLOW_RELIGIOUS = "fellow_religious"
    CONTEMPORARY = "contemporary"
    MARTYR_COMPANION = "martyr_companion"
    FAMILY = "family"
    FRIEND = "friend"
    MENTOR = "mentor"
    STUDENT = "student"
    OTHER = "other"


# ==============================================================================
# STATE OF LIFE
# ==============================================================================


class StateOfLife(BaseModel, Base):
    """State of life of the person (priest, bishop, layperson, etc.)."""

    __tablename__ = "states_of_life"

    name_pl: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    name_la: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


# ==============================================================================
# OCCUPATION
# ==============================================================================


class Occupation(BaseModel, Base):
    """Occupation or vocation of a person (e.g. priest, doctor, queen)."""

    __tablename__ = "occupations"

    name_pl: Mapped[str] = mapped_column(String(300), nullable=False)
    name_en: Mapped[str] = mapped_column(String(300), nullable=False)
    name_la: Mapped[str | None] = mapped_column(String(300), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


# ==============================================================================
# CATEGORY & TAG
# ==============================================================================


class Category(BaseModel, Base):
    """Hierarchical content category (e.g. Martyrs > Early Church Martyrs)."""

    __tablename__ = "categories"
    __table_args__ = (
        Index("ix_categories_parent_id", "parent_id"),
        {"comment": "Hierarchical content categories"},
    )

    name_pl: Mapped[str] = mapped_column(String(300), nullable=False)
    name_en: Mapped[str] = mapped_column(String(300), nullable=False)
    slug: Mapped[str] = mapped_column(String(300), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
    )
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )

    parent: Mapped[Category | None] = relationship(
        "Category", remote_side="Category.id", back_populates="children"
    )
    children: Mapped[list[Category]] = relationship("Category", back_populates="parent")


class Tag(BaseModel, Base):
    """Flat content tag for flexible cross-cutting classification."""

    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_tag_slug"),
        {"comment": "Flat content tags"},
    )

    name_pl: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(200), nullable=False)
    color: Mapped[str | None] = mapped_column(
        String(7), nullable=True, comment="Hex color for UI display"
    )


# ==============================================================================
# PERSON (core entity)
# ==============================================================================


class Person(BaseModel, Base):
    """
    Central entity representing any person in the hagiographic catalogue.

    A Person can be a saint, blessed, venerable, servant of God, or candidate.
    The ``person_type`` field determines the canonical status.

    Full-text search is supported via the ``search_vector`` tsvector column,
    which is maintained by a PostgreSQL trigger.
    """

    __tablename__ = "persons"
    __table_args__ = (
        UniqueConstraint("slug"),
        Index("ix_persons_slug", "slug"),
        Index("ix_persons_person_type", "person_type"),
        Index("ix_persons_gender", "gender"),
        Index("ix_persons_era", "era"),
        Index("ix_persons_birth_country_id", "birth_country_id"),
        Index("ix_persons_death_country_id", "death_country_id"),
        Index("ix_persons_status", "status"),
        Index(
            "ix_persons_search_vector",
            "search_vector",
            postgresql_using="gin",
        ),
        Index(
            "ix_persons_canonical_name_trgm",
            "canonical_name",
            postgresql_using="gin",
            postgresql_ops={"canonical_name": "gin_trgm_ops"},
        ),
        Index(
            "ix_persons_canonical_name_en_trgm",
            "canonical_name_en",
            postgresql_using="gin",
            postgresql_ops={"canonical_name_en": "gin_trgm_ops"},
        ),
        Index(
            "ix_persons_latin_name_trgm",
            "latin_name",
            postgresql_using="gin",
            postgresql_ops={"latin_name": "gin_trgm_ops"},
        ),
        Index(
            "ix_persons_public_canonical_name",
            "canonical_name",
            "id",
            postgresql_where=text("status = 'published' AND deleted_at IS NULL"),
        ),
        {"comment": "All persons in the hagiographic catalogue"},
    )

    # ── Identity ───────────────────────────────────────────────────────────────
    person_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PersonType.SAINT,
        server_default=text("'saint'"),
        comment="PersonType enum: saint/blessed/venerable/servant_of_god/candidate",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=PublicationStatus.DRAFT,
        server_default=text("'draft'"),
        comment="Publication status",
    )
    published_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "publication_revisions.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_persons_published_revision_id",
        ),
        nullable=True,
        index=True,
        comment="Revision currently selected for public projection; NULL uses legacy live fields",
    )

    # ── Names ──────────────────────────────────────────────────────────────────
    canonical_name: Mapped[str] = mapped_column(
        String(500),
        nullable=False,
        index=True,
        comment="Main display name (Polish)",
    )
    canonical_name_en: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="Main display name (English)"
    )
    latin_name: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="Name in Latin"
    )
    original_name: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="Name in the original language"
    )
    surnames: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="Family name(s)"
    )
    religious_name: Mapped[str | None] = mapped_column(
        String(300), nullable=True, comment="Name taken in religious life"
    )
    epithets: Mapped[list[str] | None] = mapped_column(
        JSONB, nullable=True, comment='Epithets/nicknames (e.g. ["of Assisi", "the Great"])'
    )
    slug: Mapped[str] = mapped_column(
        String(600),
        nullable=False,
        comment="URL-safe unique identifier",
    )

    # ── Demographics ───────────────────────────────────────────────────────────
    gender: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default=Gender.UNKNOWN,
        server_default=text("'unknown'"),
    )
    era: Mapped[str | None] = mapped_column(String(30), nullable=True, comment="Historical epoch")
    century: Mapped[int | None] = mapped_column(
        SmallInteger,
        nullable=True,
        comment="Century (positive = AD, negative = BC)",
    )

    # ── Dates & Years ──────────────────────────────────────────────────────────
    birth_date: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="Exact or approximate birth date as string (e.g. 'ca. 1181')",
    )
    birth_year: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="Numeric birth year for filtering"
    )
    death_date: Mapped[str | None] = mapped_column(
        String(50), nullable=True, comment="Exact or approximate death date"
    )
    death_year: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="Numeric death year for filtering"
    )

    # ── Geography ──────────────────────────────────────────────────────────────
    birth_place_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
    )
    death_place_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
    )
    birth_country_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("countries.id", ondelete="SET NULL"),
        nullable=True,
    )
    death_country_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("countries.id", ondelete="SET NULL"),
        nullable=True,
    )
    nationality_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("countries.id", ondelete="SET NULL"),
        nullable=True,
    )
    state_of_life_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("states_of_life.id", ondelete="SET NULL"),
        nullable=True,
    )

    # ── Hagiographic content ───────────────────────────────────────────────────
    summary_pl: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Short biography (Polish, max 500 chars)"
    )
    biography_pl: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Full biography in Polish"
    )
    summary_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    biography_en: Mapped[str | None] = mapped_column(Text, nullable=True)

    iconographic_attributes: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Iconographic symbols and attributes"
    )
    prayers: Mapped[str | None] = mapped_column(Text, nullable=True)
    works: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="Literary or artistic works"
    )

    # ── Liturgy ────────────────────────────────────────────────────────────────
    liturgical_color: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        comment="LiturgicalColor enum – color of vestments on feast day",
    )

    # ── Full-text search ───────────────────────────────────────────────────────
    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR,
        nullable=True,
        comment="PostgreSQL tsvector – maintained by trigger",
    )

    # ── AI ─────────────────────────────────────────────────────────────────────
    ai_summary: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="AI-generated biography summary",
    )
    ai_tags: Mapped[list[str] | None] = mapped_column(
        JSONB, nullable=True, comment="AI-generated tags"
    )

    # ── Metadata ───────────────────────────────────────────────────────────────
    is_featured: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    sort_name: Mapped[str | None] = mapped_column(
        String(600),
        nullable=True,
        index=True,
        comment="Normalised name for alphabetical sorting (no diacritics)",
    )
    external_ids: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment='External system IDs (e.g. {"wikidata": "Q123", "vatican": "P456"})',
    )

    # ── Relationships ──────────────────────────────────────────────────────────
    birth_place: Mapped[Place | None] = relationship("Place", foreign_keys=[birth_place_id])
    death_place: Mapped[Place | None] = relationship("Place", foreign_keys=[death_place_id])
    birth_country: Mapped[Country | None] = relationship("Country", foreign_keys=[birth_country_id])
    nationality: Mapped[Country | None] = relationship("Country", foreign_keys=[nationality_id])
    state_of_life: Mapped[StateOfLife | None] = relationship("StateOfLife")

    canonization: Mapped[Canonization | None] = relationship(
        "Canonization", back_populates="person", uselist=False
    )
    beatification: Mapped[Beatification | None] = relationship(
        "Beatification", back_populates="person", uselist=False
    )
    miracles: Mapped[list[Miracle]] = relationship("Miracle", back_populates="person")
    patronages: Mapped[list[Patronage]] = relationship("Patronage", back_populates="person")
    patronage_concept_assignments: Mapped[list[PersonPatronageConcept]] = relationship(
        "PersonPatronageConcept", back_populates="person", cascade="all, delete-orphan"
    )
    translations: Mapped[list[PersonTranslation]] = relationship(
        "PersonTranslation", back_populates="person", cascade="all, delete-orphan"
    )
    aliases: Mapped[list[PersonName]] = relationship(
        "PersonName", back_populates="person", cascade="all, delete-orphan"
    )
    versions: Mapped[list[PersonVersion]] = relationship(
        "PersonVersion", back_populates="person", order_by="PersonVersion.version_number"
    )
    revisions: Mapped[list[PublicationRevision]] = relationship(
        "PublicationRevision",
        back_populates="person",
        foreign_keys="PublicationRevision.person_id",
        order_by="PublicationRevision.revision_number",
        cascade="all, delete-orphan",
    )
    published_revision: Mapped[PublicationRevision | None] = relationship(
        "PublicationRevision",
        foreign_keys=[published_revision_id],
        uselist=False,
    )
    occupations: Mapped[list[PersonOccupation]] = relationship(
        "PersonOccupation", back_populates="person"
    )
    orders: Mapped[list[PersonOrder]] = relationship("PersonOrder", back_populates="person")
    categories: Mapped[list[PersonCategory]] = relationship(
        "PersonCategory", back_populates="person"
    )
    tags: Mapped[list[PersonTag]] = relationship("PersonTag", back_populates="person")
    images: Mapped[list[Image]] = relationship(
        "Image", back_populates="person", cascade="all, delete-orphan"
    )

    # AI embedding (one-to-one)
    embedding: Mapped[PersonEmbedding | None] = relationship(
        "PersonEmbedding", back_populates="person", uselist=False, cascade="all, delete-orphan"
    )

    # Relationships between persons
    relationships_as_a: Mapped[list[PersonRelationship]] = relationship(
        "PersonRelationship",
        foreign_keys="PersonRelationship.person_a_id",
        back_populates="person_a",
    )
    relationships_as_b: Mapped[list[PersonRelationship]] = relationship(
        "PersonRelationship",
        foreign_keys="PersonRelationship.person_b_id",
        back_populates="person_b",
    )

    @property
    def all_relationships(self) -> list[PersonRelationship]:
        """All relationships regardless of direction."""
        return self.relationships_as_a + self.relationships_as_b

    @property
    def avatar(self) -> Image | None:
        """Return the active primary image used as the person's avatar."""
        active_primary = (
            image for image in self.images if image.is_primary and image.deleted_at is None
        )
        return min(
            active_primary, key=lambda image: (image.sort_order, image.created_at), default=None
        )


class PersonSlugRedirect(Base):
    """Historical public slug that permanently redirects to one person."""

    __tablename__ = "person_slug_redirects"
    __table_args__ = (
        UniqueConstraint("old_slug", name="uq_person_slug_redirect_old_slug"),
        Index("ix_person_slug_redirects_person_id", "person_id"),
        {"comment": "Historical public slugs kept for permanent redirects"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    old_slug: Mapped[str] = mapped_column(String(600), nullable=False)
    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=text("now()"),
    )


# ==============================================================================
# PERSON TRANSLATION
# ==============================================================================


class PersonTranslation(BaseModel, Base):
    """Multilingual content for a Person record."""

    __tablename__ = "person_translations"
    __table_args__ = (
        UniqueConstraint("person_id", "language_code", name="uq_person_translation_lang"),
        Index("ix_person_translations_person_id", "person_id"),
        Index(
            "ix_person_translations_canonical_name_trgm",
            "canonical_name",
            postgresql_using="gin",
            postgresql_ops={"canonical_name": "gin_trgm_ops"},
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_person_translations_search_vector",
            "search_vector",
            postgresql_using="gin",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_person_translations_person_id_active",
            "person_id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Multilingual content for persons"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    language_code: Mapped[str] = mapped_column(
        String(35), nullable=False, comment="BCP 47 language tag (e.g. pl, en, la)"
    )
    canonical_name: Mapped[str | None] = mapped_column(String(500), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    biography: Mapped[str | None] = mapped_column(Text, nullable=True)
    prayers: Mapped[str | None] = mapped_column(Text, nullable=True)
    iconographic_attributes: Mapped[str | None] = mapped_column(Text, nullable=True)
    search_vector: Mapped[str | None] = mapped_column(
        TSVECTOR,
        nullable=True,
        comment="Weighted localized content maintained by a PostgreSQL trigger",
    )
    translated_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    person: Mapped[Person] = relationship("Person", back_populates="translations")


# ==============================================================================
# PERSON NAME / ALIAS
# ==============================================================================


class PersonName(BaseModel, Base):
    """A searchable birth name, alias, abbreviation, or transliteration."""

    __tablename__ = "person_names"
    __table_args__ = (
        UniqueConstraint(
            "person_id",
            "normalized_value",
            name="uq_person_name_normalized",
        ),
        Index("ix_person_names_person_id", "person_id"),
        Index("ix_person_names_normalized_value", "normalized_value"),
        Index(
            "ix_person_names_value_trgm",
            "value",
            postgresql_using="gin",
            postgresql_ops={"value": "gin_trgm_ops"},
        ),
        Index(
            "ix_person_names_person_id_active",
            "person_id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_person_names_normalized_value_active",
            "normalized_value",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_person_names_value_trgm_active",
            "value",
            postgresql_using="gin",
            postgresql_ops={"value": "gin_trgm_ops"},
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Searchable alternative names for hagiographic persons"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(500), nullable=False)
    language_code: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        default="pl",
        server_default=text("'pl'"),
    )
    kind: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=PersonNameKind.ALIAS,
        server_default=text("'alias'"),
    )

    person: Mapped[Person] = relationship("Person", back_populates="aliases")


# ==============================================================================
# POPE
# ==============================================================================


class Pope(BaseModel, Base):
    """
    Pontiff of the Catholic Church.

    The Pope is linked to a Person record (they may also be a saint).
    This table captures the pontificate-specific information.
    """

    __tablename__ = "popes"
    __table_args__ = (
        UniqueConstraint("papal_name", "pontificate_start", name="uq_pope_pontificate"),
        {"comment": "Popes – pontiffs of the Catholic Church"},
    )

    person_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="SET NULL"),
        nullable=True,
        comment="Link to Person record if the pope is also canonized/beatified",
    )
    papal_name: Mapped[str] = mapped_column(
        String(300), nullable=False, comment="Full papal name (e.g. John Paul II)"
    )
    pontificate_start: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pontificate_end: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pontificate_start_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pontificate_end_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    regnal_number: Mapped[int | None] = mapped_column(
        Integer, nullable=True, comment="Regnal number (e.g. 2 for John Paul II)"
    )
    birth_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    nationality_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("countries.id", ondelete="SET NULL"),
        nullable=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person | None] = relationship("Person")


# ==============================================================================
# CANONIZATION
# ==============================================================================


class Canonization(BaseModel, Base):
    """Record of a person's formal canonization."""

    __tablename__ = "canonizations"
    __table_args__ = (
        UniqueConstraint("person_id", name="uq_canonization_person"),
        {"comment": "Canonization records"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    pope_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("popes.id", ondelete="SET NULL"),
        nullable=True,
    )
    canonization_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    canonization_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    authority: Mapped[str | None] = mapped_column(String(300), nullable=True)
    place_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
    )
    decree_number: Mapped[str | None] = mapped_column(String(200), nullable=True)
    acta_reference: Mapped[str | None] = mapped_column(
        String(500), nullable=True, comment="Reference to Acta Apostolicae Sedis"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship("Person", back_populates="canonization")
    pope: Mapped[Pope | None] = relationship("Pope")
    place: Mapped[Place | None] = relationship("Place")


# ==============================================================================
# BEATIFICATION
# ==============================================================================


class Beatification(BaseModel, Base):
    """Record of a person's beatification."""

    __tablename__ = "beatifications"
    __table_args__ = (
        UniqueConstraint("person_id", name="uq_beatification_person"),
        {"comment": "Beatification records"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    pope_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("popes.id", ondelete="SET NULL"),
        nullable=True,
    )
    beatification_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    beatification_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    place_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
    )
    decree_number: Mapped[str | None] = mapped_column(String(200), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship("Person", back_populates="beatification")
    pope: Mapped[Pope | None] = relationship("Pope")
    place: Mapped[Place | None] = relationship("Place")


# ==============================================================================
# MIRACLE
# ==============================================================================


class Miracle(BaseModel, Base):
    """A miracle attributed to a person's intercession."""

    __tablename__ = "miracles"
    __table_args__ = (
        Index("ix_miracles_person_id", "person_id"),
        Index("ix_miracles_status", "verification_status"),
        {"comment": "Miracles attributed to persons"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    place_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
    )
    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default=MiracleStatus.REPORTED,
        server_default=text("'reported'"),
    )
    used_for_beatification: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    used_for_canonization: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship("Person", back_populates="miracles")
    place: Mapped[Place | None] = relationship("Place")


# ==============================================================================
# PATRONAGE
# ==============================================================================


class Patronage(BaseModel, Base):
    """A patronage attributed to a person (patron of a country, city, profession, etc.)."""

    __tablename__ = "patronages"
    __table_args__ = (
        Index("ix_patronages_person_id", "person_id"),
        Index("ix_patronages_type", "patronage_type"),
        Index(
            "ix_patronages_name_pl_trgm",
            "name_pl",
            postgresql_using="gin",
            postgresql_ops={"name_pl": "gin_trgm_ops"},
        ),
        Index(
            "ix_patronages_name_en_trgm",
            "name_en",
            postgresql_using="gin",
            postgresql_ops={"name_en": "gin_trgm_ops"},
        ),
        Index(
            "ix_patronages_description_trgm",
            "description",
            postgresql_using="gin",
            postgresql_ops={"description": "gin_trgm_ops"},
        ),
        Index(
            "ix_patronages_person_id_active",
            "person_id",
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_patronages_name_pl_trgm_active",
            "name_pl",
            postgresql_using="gin",
            postgresql_ops={"name_pl": "gin_trgm_ops"},
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_patronages_name_en_trgm_active",
            "name_en",
            postgresql_using="gin",
            postgresql_ops={"name_en": "gin_trgm_ops"},
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_patronages_description_trgm_active",
            "description",
            postgresql_using="gin",
            postgresql_ops={"description": "gin_trgm_ops"},
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_patronages_type_trgm",
            "patronage_type",
            postgresql_using="gin",
            postgresql_ops={"patronage_type": "gin_trgm_ops"},
            postgresql_where=text("deleted_at IS NULL"),
        ),
        {"comment": "Patronages attributed to persons"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    patronage_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="country/city/diocese/profession/illness/other",
    )
    name_pl: Mapped[str] = mapped_column(
        String(500), nullable=False, comment="What/who is patronized (Polish)"
    )
    name_en: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    country_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("countries.id", ondelete="SET NULL"),
        nullable=True,
        comment="Country referenced if type=country",
    )
    is_official: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
        comment="True if confirmed by official Church declaration",
    )

    person: Mapped[Person] = relationship("Person", back_populates="patronages")
    concept_assignments: Mapped[list[PersonPatronageConcept]] = relationship(
        "PersonPatronageConcept", back_populates="source_patronage"
    )


# ==============================================================================
# PATRONAGE CONCEPTS
# ==============================================================================


class PatronageConcept(BaseModel, Base):
    """Canonical, reviewable concept that groups patronage source labels."""

    __tablename__ = "patronage_concepts"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_patronage_concepts_slug"),
        Index("ix_patronage_concepts_status", "status"),
        Index("ix_patronage_concepts_type", "patronage_type"),
        Index("ix_patronage_concepts_name_pl", "name_pl"),
        {"comment": "Reviewed canonical patronage concepts"},
    )

    slug: Mapped[str] = mapped_column(String(300), nullable=False)
    patronage_type: Mapped[str] = mapped_column(String(50), nullable=False)
    name_pl: Mapped[str] = mapped_column(String(500), nullable=False)
    name_en: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=PatronageConceptStatus.DRAFT,
        server_default=text("'draft'"),
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    aliases: Mapped[list[ConceptAlias]] = relationship(
        "ConceptAlias", back_populates="concept", cascade="all, delete-orphan"
    )
    assignments: Mapped[list[PersonPatronageConcept]] = relationship(
        "PersonPatronageConcept", back_populates="concept", cascade="all, delete-orphan"
    )


class ConceptAlias(BaseModel, Base):
    """Reviewed alternate label for a canonical patronage concept."""

    __tablename__ = "concept_aliases"
    __table_args__ = (
        UniqueConstraint(
            "concept_id",
            "normalized_value",
            "language_code",
            name="uq_concept_aliases_concept_value_language",
        ),
        Index("ix_concept_aliases_normalized_value", "normalized_value"),
        {"comment": "Reviewed aliases for canonical concepts"},
    )

    concept_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patronage_concepts.id", ondelete="CASCADE"), nullable=False
    )
    value: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(500), nullable=False)
    language_code: Mapped[str] = mapped_column(
        String(10), nullable=False, default="pl", server_default=text("'pl'")
    )
    alias_kind: Mapped[str] = mapped_column(
        String(20), nullable=False, default=ConceptAliasKind.COMMON, server_default=text("'common'")
    )
    source_reference: Mapped[str | None] = mapped_column(Text, nullable=True)

    concept: Mapped[PatronageConcept] = relationship("PatronageConcept", back_populates="aliases")


class PersonPatronageConcept(Base):
    """Reviewable relation between a person and a canonical patronage concept."""

    __tablename__ = "person_patronage_concepts"
    __table_args__ = (
        Index("ix_person_patronage_concepts_status", "status"),
        Index("ix_person_patronage_concepts_source", "source_patronage_id"),
        {"comment": "Reviewed person-to-patronage concept assignments"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("persons.id", ondelete="CASCADE"), primary_key=True
    )
    concept_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patronage_concepts.id", ondelete="CASCADE"), primary_key=True
    )
    source_patronage_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patronages.id", ondelete="SET NULL"), nullable=True
    )
    source_patronage_type: Mapped[str] = mapped_column(String(50), nullable=False)
    source_label: Mapped[str] = mapped_column(String(500), nullable=False)
    evidence_reference: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ConceptAssignmentStatus.PENDING,
        server_default=text("'pending'"),
    )
    assigned_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship("Person", back_populates="patronage_concept_assignments")
    concept: Mapped[PatronageConcept] = relationship(
        "PatronageConcept", back_populates="assignments"
    )
    source_patronage: Mapped[Patronage | None] = relationship(
        "Patronage", back_populates="concept_assignments"
    )


# ==============================================================================
# RELIC
# ==============================================================================


class Relic(BaseModel, Base):
    """A relic of a person kept in a specific church."""

    __tablename__ = "relics"
    __table_args__ = (
        Index("ix_relics_person_id", "person_id"),
        {"comment": "Relics of persons"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    relic_class: Mapped[str | None] = mapped_column(
        String(10),
        nullable=True,
        comment="Relic class: 1st (body part), 2nd (object), 3rd (touched)",
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    church_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("churches.id", ondelete="SET NULL"),
        nullable=True,
    )
    place_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("places.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_authenticated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    authentication_document: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship("Person")


# ==============================================================================
# PERSON QUOTE
# ==============================================================================


class PersonQuote(BaseModel, Base):
    """A notable quote attributed to or about a person."""

    __tablename__ = "person_quotes"

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    quote_pl: Mapped[str] = mapped_column(Text, nullable=False)
    quote_en: Mapped[str | None] = mapped_column(Text, nullable=True)
    quote_la: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_attributed: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="True = said by the person; False = said about them",
    )

    person: Mapped[Person] = relationship("Person")


# ==============================================================================
# PERSON RELATIONSHIP
# ==============================================================================


class PersonRelationship(BaseModel, Base):
    """Relationship between two persons in the hagiographic catalogue."""

    __tablename__ = "person_relationships"
    __table_args__ = (
        Index("ix_person_relationships_a", "person_a_id"),
        Index("ix_person_relationships_b", "person_b_id"),
        {"comment": "Relationships between persons"},
    )

    person_a_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    person_b_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    relationship_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        comment="RelationshipType enum value",
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_bidirectional: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
        comment="True = the relationship is mutual",
    )

    person_a: Mapped[Person] = relationship(
        "Person", foreign_keys=[person_a_id], back_populates="relationships_as_a"
    )
    person_b: Mapped[Person] = relationship(
        "Person", foreign_keys=[person_b_id], back_populates="relationships_as_b"
    )


# ==============================================================================
# PERSON VERSION (audit snapshot)
# ==============================================================================


class PersonVersion(Base):
    """
    Immutable snapshot of a Person record at a given version.

    Created on every update. Enables full history browsing and rollback.
    """

    __tablename__ = "person_versions"
    __table_args__ = (
        UniqueConstraint("person_id", "version_number", name="uq_person_version_number"),
        Index("ix_person_versions_person_id", "person_id"),
        {"comment": "Versioned snapshots of person records"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
    )
    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, comment="Full serialized Person record at this version"
    )
    changed_by_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    changed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship("Person", back_populates="versions")


# ==============================================================================
# PUBLICATION REVISION (isolated editorial draft)
# ==============================================================================


class PublicationRevision(BaseModel, Base):
    """Editable snapshot based on one immutable person version.

    A revision is intentionally separate from ``Person`` so creating a draft
    cannot change the public row. Later workflow steps can edit and publish the
    payload atomically.
    """

    __tablename__ = "publication_revisions"
    __table_args__ = (
        UniqueConstraint("person_id", "revision_number", name="uq_publication_revision_number"),
        Index("ix_publication_revisions_person_status", "person_id", "status"),
        {"comment": "Isolated editorial snapshots for published person content"},
    )

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=PublicationRevisionStatus.DRAFT,
        server_default=text("'draft'"),
    )
    base_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        comment="Person.version from which this revision was created",
    )
    base_revision_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("publication_revisions.id", ondelete="SET NULL"),
        nullable=True,
    )
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="Versioned editorial payload, never read by public queries directly",
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    change_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship(
        "Person",
        back_populates="revisions",
        foreign_keys=[person_id],
    )
    publication_exceptions: Mapped[list[PublicationException]] = relationship(
        "PublicationException",
        back_populates="revision",
        passive_deletes=True,
    )


class PublicationException(BaseModel, Base):
    """One reviewer-approved, time-limited exception for a specific revision."""

    __tablename__ = "publication_exceptions"
    __table_args__ = (
        Index(
            "ix_publication_exceptions_open_revision",
            "revision_id",
            "expires_at",
            postgresql_where=text("consumed_at IS NULL AND deleted_at IS NULL"),
        ),
        {"comment": "Audited exceptions to the active-source publication gate"},
    )

    revision_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("publication_revisions.id", ondelete="CASCADE"),
        nullable=False,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    approver_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    revision: Mapped[PublicationRevision] = relationship(
        "PublicationRevision",
        back_populates="publication_exceptions",
    )


# ==============================================================================
# MANY-TO-MANY ASSOCIATIONS
# ==============================================================================


class PersonOccupation(Base):
    """Association: Person ↔ Occupation."""

    __tablename__ = "person_occupations"
    __table_args__ = (Index("ix_person_occupations_occupation_id", "occupation_id"),)

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        primary_key=True,
    )
    occupation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("occupations.id", ondelete="CASCADE"),
        primary_key=True,
    )

    person: Mapped[Person] = relationship("Person", back_populates="occupations")
    occupation: Mapped[Occupation] = relationship("Occupation")


class PersonOrder(Base):
    """Association: Person ↔ ReligiousOrder."""

    __tablename__ = "person_orders"
    __table_args__ = (Index("ix_person_orders_order_id", "order_id"),)

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        primary_key=True,
    )
    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("religious_orders.id", ondelete="CASCADE"),
        primary_key=True,
    )
    entry_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    exit_date: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_founder: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    membership_type: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="member",
        server_default=text("'member'"),
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    person: Mapped[Person] = relationship("Person", back_populates="orders")
    order: Mapped[ReligiousOrder] = relationship("ReligiousOrder", back_populates="memberships")


class PersonCategory(Base):
    """Association: Person ↔ Category."""

    __tablename__ = "person_categories"

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        primary_key=True,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="CASCADE"),
        primary_key=True,
    )

    person: Mapped[Person] = relationship("Person", back_populates="categories")
    category: Mapped[Category] = relationship("Category")


class PersonTag(Base):
    """Association: Person ↔ Tag."""

    __tablename__ = "person_tags"

    person_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("persons.id", ondelete="CASCADE"),
        primary_key=True,
    )
    tag_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    )

    person: Mapped[Person] = relationship("Person", back_populates="tags")
    tag: Mapped[Tag] = relationship("Tag")
