"""AI-assisted summary and tag generation use cases."""

from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.services.audit_service import AuditContext, add_audit_log
from src.domain.hagiography.models import Person
from src.domain.identity.models import AuditAction
from src.infrastructure.ai.summarizer import SummaryService, get_summary_service


class AISuggestionGenerationConflictError(ValueError):
    """Raised when profile content or another suggestion changed during generation."""

    def __init__(self, kind: Literal["summary", "tags"]) -> None:
        self.kind = kind
        super().__init__(
            "Profil lub sugestia zmieniły się podczas generowania. Odśwież i spróbuj ponownie."
        )


class AISummaryService:
    """Generate non-destructive AI drafts for one person profile."""

    def __init__(
        self,
        db: AsyncSession,
        summary_service: SummaryService | None = None,
    ) -> None:
        self._db = db
        self._summaries = summary_service or get_summary_service()

    @property
    def summary_provider(self) -> str:
        """Return the configured summary and tagging provider identifier."""
        return self._summaries.provider_name

    async def generate_summary(
        self,
        person_id: uuid.UUID,
        max_words: int = 100,
        *,
        user_id: uuid.UUID | None = None,
        audit_context: AuditContext | None = None,
    ) -> str | None:
        """Generate and persist a working summary for one active person."""
        person = await self._get_person(person_id)
        if person is None:
            return None

        biography = person.biography_pl or person.summary_pl or ""
        if not biography.strip():
            return ""

        expected_version = person.version
        previous_value = person.ai_summary
        summary = await self._summaries.summarize(biography, max_words=max_words)
        person = await self._lock_person_for_suggestion(
            person_id,
            expected_version=expected_version,
            kind="summary",
            previous_value=previous_value,
        )
        if person is None:
            return None
        person.ai_summary = summary
        await self._db.flush()
        self._audit_suggestion_write(
            person,
            kind="summary",
            previous_value=previous_value,
            new_value=summary,
            user_id=user_id,
            audit_context=audit_context,
        )
        await self._db.flush()
        return summary

    async def extract_person_tags(
        self,
        person_id: uuid.UUID,
        *,
        user_id: uuid.UUID | None = None,
        audit_context: AuditContext | None = None,
    ) -> list[str]:
        """Generate and persist tag suggestions for one active person."""
        person = await self._get_person(person_id)
        if person is None:
            return []

        expected_version = person.version
        previous_value = person.ai_tags
        tags = await self._summaries.extract_tags(
            person.biography_pl or "",
            person.canonical_name,
        )
        person = await self._lock_person_for_suggestion(
            person_id,
            expected_version=expected_version,
            kind="tags",
            previous_value=previous_value,
        )
        if person is None:
            return []
        person.ai_tags = tags
        await self._db.flush()
        self._audit_suggestion_write(
            person,
            kind="tags",
            previous_value=previous_value,
            new_value=tags,
            user_id=user_id,
            audit_context=audit_context,
        )
        await self._db.flush()
        return tags

    async def _lock_person_for_suggestion(
        self,
        person_id: uuid.UUID,
        *,
        expected_version: int,
        kind: Literal["summary", "tags"],
        previous_value: object,
    ) -> Person | None:
        """Serialize suggestion persistence and reject stale AI results."""
        person = await self._db.scalar(
            select(Person)
            .where(Person.id == person_id, Person.deleted_at.is_(None))
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if person is None:
            return None
        current_value = person.ai_summary if kind == "summary" else person.ai_tags
        if person.version != expected_version or current_value != previous_value:
            raise AISuggestionGenerationConflictError(kind)
        return person

    def _audit_suggestion_write(
        self,
        person: Person,
        *,
        kind: Literal["summary", "tags"],
        previous_value: object,
        new_value: object,
        user_id: uuid.UUID | None,
        audit_context: AuditContext | None,
    ) -> None:
        """Audit internal AI proposal changes without advancing public content version."""
        add_audit_log(
            self._db,
            context=audit_context or AuditContext.for_user(user_id),
            action=AuditAction.UPDATE,
            resource_type="persons",
            resource_id=person.id,
            old_value={f"ai_{kind}": previous_value},
            new_value={f"ai_{kind}": new_value},
            extra_metadata={
                "operation": f"generate_ai_{kind}_suggestion",
                "person_version": person.version,
                "public_content_changed": False,
            },
        )

    async def _get_person(self, person_id: uuid.UUID) -> Person | None:
        result = await self._db.execute(
            select(Person).where(Person.id == person_id, Person.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()
