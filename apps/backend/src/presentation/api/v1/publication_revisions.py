"""Protected mutation endpoints for isolated person revisions."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from src.application.services.person_service import PersonVersionConflictError
from src.application.services.publication_revision_service import (
    PublicationRevisionNotFoundError,
    PublicationRevisionPayloadError,
    PublicationRevisionPublicationBlockedError,
    PublicationRevisionService,
    PublicationRevisionStateError,
    PublicationRevisionVersionConflictError,
)
from src.domain.identity.models import User
from src.domain.hagiography.models import PublicationException
from src.infrastructure.cache.calendar_cache import CalendarResponseCache
from src.infrastructure.cache.redis_client import RedisClient, get_redis
from src.infrastructure.db.session import get_db_session
from src.presentation.api.v1.auth.router import require_permission
from src.presentation.api.v1.persons.schemas import (
    PersonRevisionReviewDecisionCommand,
    PersonRevisionSchema,
    PersonRevisionWorkflowCommand,
    RollbackPersonRevisionCommand,
    UpdatePersonRevisionCommand,
)
from src.presentation.audit import audit_context_from_request

router = APIRouter()


@router.post(
    "/{revision_id}/rollback",
    response_model=PersonRevisionSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Prepare a rollback as a new person revision",
    description=(
        "Create a new isolated draft from an earlier published snapshot. "
        "The selected public profile remains unchanged until normal review and publication."
    ),
)
async def rollback_person_revision(
    revision_id: uuid.UUID,
    data: RollbackPersonRevisionCommand,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission("persons", "update")),
) -> PersonRevisionSchema:
    """Start a new draft from an older published revision."""
    try:
        revision = await PublicationRevisionService(db).create_rollback_draft(
            revision_id,
            expected_version=data.expected_version,
            author_id=current_user.id,
            audit_context=audit_context_from_request(request, current_user),
        )
    except PublicationRevisionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PublicationRevisionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PublicationRevisionConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PersonVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "person_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    return PersonRevisionSchema.model_validate(revision)


class CreatePublicationExceptionSchema(BaseModel):
    """Reviewer input for a temporary exception to the missing-source blocker."""

    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=20, max_length=1000)
    expires_at: datetime

    @field_validator("reason", mode="before")
    @classmethod
    def normalize_reason(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip()
        if len(normalized) < 20:
            raise ValueError("Uzasadnienie musi zawierać co najmniej 20 znaków")
        return normalized

    @field_validator("expires_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Podaj datę wygaśnięcia ze strefą czasową")
        return value

    model_config = ConfigDict(extra="forbid")


class PublicationExceptionSchema(BaseModel):
    """Audited publication exception returned to a reviewer."""

    id: uuid.UUID
    revision_id: uuid.UUID
    reason: str
    approver_id: uuid.UUID
    expires_at: datetime
    consumed_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


@router.patch(
    "/{revision_id}",
    response_model=PersonRevisionSchema,
    summary="Update an isolated person revision",
    description=(
        "Merge editable profile fields into a draft revision without changing the public profile."
    ),
)
async def update_person_revision(
    revision_id: uuid.UUID,
    data: UpdatePersonRevisionCommand,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission("persons", "update")),
) -> PersonRevisionSchema:
    """Patch one draft revision using its optimistic-lock version."""
    try:
        revision = await PublicationRevisionService(db).update_draft(
            revision_id,
            expected_version=data.expected_version,
            changes=data.changes,
            author_id=current_user.id,
            audit_context=audit_context_from_request(request, current_user),
            change_summary=data.change_summary,
        )
    except PublicationRevisionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PublicationRevisionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PublicationRevisionPayloadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(exc), "details": exc.details},
        ) from exc
    except PublicationRevisionVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "publication_revision_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    return PersonRevisionSchema.model_validate(revision)


@router.post(
    "/{revision_id}/submit",
    response_model=PersonRevisionSchema,
    summary="Submit a person revision for review",
)
async def submit_person_revision(
    revision_id: uuid.UUID,
    data: PersonRevisionWorkflowCommand,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission("persons", "submit")),
) -> PersonRevisionSchema:
    """Move a draft revision to review without changing public content."""
    try:
        revision = await PublicationRevisionService(db).submit_for_review(
            revision_id,
            expected_version=data.expected_version,
            author_id=current_user.id,
            audit_context=audit_context_from_request(request, current_user),
            note=data.note,
        )
    except PublicationRevisionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PublicationRevisionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PublicationRevisionVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "publication_revision_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    return PersonRevisionSchema.model_validate(revision)


@router.post(
    "/{revision_id}/return",
    response_model=PersonRevisionSchema,
    summary="Return a person revision to the editor",
)
async def return_person_revision(
    revision_id: uuid.UUID,
    data: PersonRevisionReviewDecisionCommand,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission("persons", "review")),
) -> PersonRevisionSchema:
    """Return a review revision to draft with an explanation for the editor."""
    try:
        revision = await PublicationRevisionService(db).return_to_draft(
            revision_id,
            expected_version=data.expected_version,
            note=data.note,
            author_id=current_user.id,
            audit_context=audit_context_from_request(request, current_user),
        )
    except PublicationRevisionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PublicationRevisionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PublicationRevisionPayloadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(exc), "details": exc.details},
        ) from exc
    except PublicationRevisionVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "publication_revision_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    return PersonRevisionSchema.model_validate(revision)


@router.post(
    "/{revision_id}/reject",
    response_model=PersonRevisionSchema,
    summary="Reject a person revision",
)
async def reject_person_revision(
    revision_id: uuid.UUID,
    data: PersonRevisionReviewDecisionCommand,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission("persons", "review")),
) -> PersonRevisionSchema:
    """Reject a review revision while retaining its audit history."""
    try:
        revision = await PublicationRevisionService(db).reject(
            revision_id,
            expected_version=data.expected_version,
            note=data.note,
            author_id=current_user.id,
            audit_context=audit_context_from_request(request, current_user),
        )
    except PublicationRevisionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PublicationRevisionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PublicationRevisionPayloadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(exc), "details": exc.details},
        ) from exc
    except PublicationRevisionVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "publication_revision_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    return PersonRevisionSchema.model_validate(revision)


@router.post(
    "/{revision_id}/publish",
    response_model=PersonRevisionSchema,
    summary="Publish a reviewed person revision",
    description=(
        "Apply the reviewed scalar profile snapshot to the live person atomically and mark it published."
    ),
)
async def publish_person_revision(
    revision_id: uuid.UUID,
    data: PersonRevisionWorkflowCommand,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    redis: RedisClient = Depends(get_redis),
    current_user: User = Depends(require_permission("persons", "review")),
) -> PersonRevisionSchema:
    """Publish a review revision using the reviewer permission."""
    try:
        revision = await PublicationRevisionService(db).publish(
            revision_id,
            expected_version=data.expected_version,
            author_id=current_user.id,
            audit_context=audit_context_from_request(request, current_user),
            note=data.note,
        )
    except PublicationRevisionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PublicationRevisionPublicationBlockedError as exc:
        blockers = [item.model_dump(mode="json") for item in exc.blockers]
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "publication_blocked",
                "blockers": blockers,
                "details": blockers,
            },
        ) from exc
    except PublicationRevisionStateError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except PublicationRevisionPayloadError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(exc), "details": exc.details},
        ) from exc
    except PublicationRevisionVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "publication_revision_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    except PersonVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "person_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    await CalendarResponseCache(redis).invalidate_all()
    return PersonRevisionSchema.model_validate(revision)


@router.post(
    "/{revision_id}/publication-exceptions",
    response_model=PublicationExceptionSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Approve a temporary source exception for a person revision",
)
async def create_publication_exception(
    revision_id: uuid.UUID,
    data: CreatePublicationExceptionSchema,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_permission("persons", "review")),
) -> PublicationExceptionSchema:
    """Record an expiring reviewer exception only when missing sources is the sole blocker."""
    try:
        exception = await PublicationRevisionService(db).create_publication_exception(
            revision_id,
            expected_version=data.expected_version,
            reason=data.reason,
            expires_at=data.expires_at,
            approver_id=current_user.id,
            audit_context=audit_context_from_request(request, current_user),
        )
    except PublicationRevisionNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PublicationRevisionVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "publication_revision_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    except PublicationRevisionStateError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"message": str(exc), "code": "publication_exception_not_allowed"},
        ) from exc
    except PersonVersionConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "code": "person_version_conflict",
                "expected_version": exc.expected_version,
                "current_version": exc.current_version,
            },
        ) from exc
    return PublicationExceptionSchema.model_validate(exception)
