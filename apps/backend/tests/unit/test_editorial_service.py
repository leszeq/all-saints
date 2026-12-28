"""Unit coverage for editorial quality rules and workflow transitions."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from src.application.services import editorial_workflow_service as workflow_module
from src.application.services.editorial_quality import EditorialQualityPolicy
from src.application.services.editorial_workflow_service import (
    EditorialAuthorizationError,
    EditorialTransitionError,
    EditorialWorkflowService,
)
from src.application.services.publication_policy import PublicationPolicy
from src.domain.hagiography.models import PublicationStatus
from src.presentation.api.v1.editorial.router import _transition_error_detail


def make_person(**overrides):
    values = {
        "id": uuid4(),
        "status": PublicationStatus.DRAFT.value,
        "biography_pl": "Biogram",
        "summary_pl": "Streszczenie",
        "birth_year": 1900,
        "death_year": 1980,
        "state_of_life_id": uuid4(),
        "images": [],
        "updated_at": None,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def patch_person_services(monkeypatch, service):
    monkeypatch.setattr(workflow_module, "PersonQueryService", lambda _db: service)
    monkeypatch.setattr(workflow_module, "PersonService", lambda _db: service)


def test_quality_issues_describe_concrete_missing_data():
    person = make_person(
        biography_pl=" ",
        summary_pl=None,
        birth_year=None,
        death_year=None,
        state_of_life_id=None,
    )

    issues = EditorialQualityPolicy.issues(
        person,
        source_count=0,
        image_count=0,
        unknown_license_count=0,
    )

    assert {issue.code for issue in issues} == {
        "missing_biography",
        "missing_summary",
        "missing_sources",
        "missing_image",
        "missing_dates",
        "missing_state_of_life",
    }
    biography_issue = next(issue for issue in issues if issue.code == "missing_biography")
    assert biography_issue.rule_version == EditorialQualityPolicy.RULE_VERSION
    assert biography_issue.field == "biography_pl"
    assert biography_issue.evidence == "Pole biogramu jest puste lub zawiera wyłącznie białe znaki."
    assert biography_issue.severity == "critical"


def test_completeness_score_has_a_transparent_100_point_breakdown():
    person = make_person(summary_pl="Streszczenie", biography_pl="Biogram")

    criteria = EditorialQualityPolicy.completeness_criteria(
        person,
        source_count=1,
        image_count=1,
        unknown_license_count=0,
    )

    assert sum(criterion.weight for criterion in criteria) == 100
    assert all(criterion.completed for criterion in criteria)
    assert {criterion.key: criterion.weight for criterion in criteria}["sources"] == 15


def test_completeness_dimensions_separate_content_sources_and_media():
    criteria = EditorialQualityPolicy.completeness_criteria(
        make_person(
            summary_pl=None,
            biography_pl=" ",
            birth_year=None,
            death_year=None,
            state_of_life_id=None,
        ),
        source_count=0,
        image_count=1,
        unknown_license_count=1,
    )

    assert EditorialQualityPolicy.completeness_dimensions(criteria) == (14, 0, 67)


def test_publication_blockers_require_an_active_source():
    person = make_person()

    blockers = EditorialQualityPolicy.publication_blockers(
        person,
        source_count=0,
        image_count=0,
        unknown_license_count=0,
    )

    assert [issue.code for issue in blockers] == ["missing_sources"]


def test_publication_policy_orders_blockers_and_exposes_one_actionable_message():
    issues = [
        SimpleNamespace(code="unknown_image_license", label="Nieznana licencja obrazu"),
        SimpleNamespace(code="missing_sources", label="Brak przypisanych źródeł"),
        SimpleNamespace(code="missing_summary", label="Brak streszczenia"),
        SimpleNamespace(code="missing_image", label="Brak obrazu"),
    ]

    blockers = PublicationPolicy.blockers(issues)

    assert [issue.code for issue in blockers] == ["missing_summary", "missing_sources", "unknown_image_license"]
    assert PublicationPolicy.rejection_message(blockers) == (
        "Publikacja wymaga uzupełnienia: brak streszczenia, "
        "brak przypisanych źródeł, nieznana licencja obrazu"
    )


def test_editorial_transition_error_exposes_typed_publication_blockers():
    issues = EditorialQualityPolicy.issues(
        make_person(),
        source_count=0,
        image_count=0,
        unknown_license_count=0,
    )
    blockers = [issue for issue in issues if issue.code == "missing_sources"]
    error = EditorialTransitionError(
        "Publikacja wymaga uzupełnienia: brak przypisanych źródeł",
        blockers=blockers,
    )

    detail = _transition_error_detail(error)

    assert detail["code"] == "publication_blocked"
    assert detail["details"] == detail["blockers"]
    assert detail["blockers"] == [
        {
            "code": "missing_sources",
            "label": "Brak przypisanych źródeł",
            "rule_version": "editorial-quality.v1",
            "field": "person_sources",
            "evidence": "Brak aktywnych przypisań do istniejących źródeł.",
            "severity": "warning",
        }
    ]


def test_duplicate_key_normalizes_hagiographic_prefixes_and_diacritics():
    assert EditorialQualityPolicy.normalize_duplicate_key("Św. Rita z Cascii") == "rita z cascii"
    assert (
        EditorialQualityPolicy.normalize_duplicate_key("Błogosławiony Jerzy Popiełuszko")
        == "jerzy popieluszko"
    )


@pytest.mark.asyncio
async def test_transition_moves_draft_to_review_and_records_editor(monkeypatch):
    person = make_person()
    updated = make_person(
        id=person.id,
        status=PublicationStatus.REVIEW.value,
        updated_at="2026-08-26T10:00:00+00:00",
    )
    person_service = SimpleNamespace(
        get_by_id_or_slug=AsyncMock(return_value=person),
        update_person=AsyncMock(return_value=updated),
    )
    patch_person_services(monkeypatch, person_service)
    editor_id = uuid4()

    result = await EditorialWorkflowService(SimpleNamespace()).transition(
        person.id,
        PublicationStatus.REVIEW,
        user_id=editor_id,
        granted_permissions={"persons:submit"},
    )

    assert result.previous_status == PublicationStatus.DRAFT
    assert result.status == PublicationStatus.REVIEW
    update = person_service.update_person.await_args.args[1]
    assert update.status == PublicationStatus.REVIEW
    assert "draft → review" in update.change_summary
    assert person_service.update_person.await_args.kwargs["user_id"] == editor_id
    assert person_service.update_person.await_args.kwargs["allow_status_change"] is True


@pytest.mark.asyncio
async def test_transition_rejects_skipping_review(monkeypatch):
    person = make_person()
    person_service = SimpleNamespace(get_by_id_or_slug=AsyncMock(return_value=person))
    patch_person_services(monkeypatch, person_service)

    with pytest.raises(EditorialTransitionError, match="nie jest dozwolone"):
        await EditorialWorkflowService(SimpleNamespace()).transition(
            person.id,
            PublicationStatus.PUBLISHED,
            user_id=uuid4(),
            granted_permissions={"persons:publish"},
        )


@pytest.mark.asyncio
async def test_review_acceptance_requires_dedicated_review_permission(monkeypatch):
    person = make_person(status=PublicationStatus.REVIEW.value)
    person_service = SimpleNamespace(get_by_id_or_slug=AsyncMock(return_value=person))
    patch_person_services(monkeypatch, person_service)

    with pytest.raises(EditorialAuthorizationError, match="persons:review"):
        await EditorialWorkflowService(SimpleNamespace()).transition(
            person.id,
            PublicationStatus.PUBLISHED,
            user_id=uuid4(),
            granted_permissions={"persons:update"},
        )


@pytest.mark.asyncio
async def test_reviewer_can_accept_complete_record_without_generic_update_permission(monkeypatch):
    person = make_person(status=PublicationStatus.REVIEW.value)
    updated = make_person(
        id=person.id,
        status=PublicationStatus.PUBLISHED.value,
        updated_at="2026-08-30T10:00:00+00:00",
    )
    person_service = SimpleNamespace(
        get_by_id_or_slug=AsyncMock(return_value=person),
        update_person=AsyncMock(return_value=updated),
    )
    patch_person_services(monkeypatch, person_service)
    db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one=lambda: 1)),
    )

    result = await EditorialWorkflowService(db).transition(
        person.id,
        PublicationStatus.PUBLISHED,
        user_id=uuid4(),
        granted_permissions={"persons:review"},
    )

    assert result.status == PublicationStatus.PUBLISHED


@pytest.mark.asyncio
async def test_return_to_editor_requires_a_comment(monkeypatch):
    person = make_person(status=PublicationStatus.REVIEW.value)
    person_service = SimpleNamespace(get_by_id_or_slug=AsyncMock(return_value=person))
    patch_person_services(monkeypatch, person_service)

    with pytest.raises(EditorialTransitionError, match="komentarza"):
        await EditorialWorkflowService(SimpleNamespace()).transition(
            person.id,
            PublicationStatus.DRAFT,
            user_id=uuid4(),
            granted_permissions={"persons:review"},
            note="  ",
        )


@pytest.mark.asyncio
async def test_unpublish_transition_requires_dedicated_permission(monkeypatch):
    person = make_person(status=PublicationStatus.PUBLISHED.value)
    person_service = SimpleNamespace(get_by_id_or_slug=AsyncMock(return_value=person))
    patch_person_services(monkeypatch, person_service)

    with pytest.raises(EditorialAuthorizationError, match="persons:publish"):
        await EditorialWorkflowService(SimpleNamespace()).transition(
            person.id,
            PublicationStatus.REVIEW,
            user_id=uuid4(),
            granted_permissions={"persons:review"},
        )
