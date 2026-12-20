"""Outbox delivery is retryable and does not persist transport details."""

import asyncio
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest

from src.core.config import settings
from src.workers.tasks import ai as ai_tasks
from src.workers.tasks import outbox as outbox_dispatcher


def test_task_runner_reuses_event_loop_for_pooled_async_database_connections() -> None:
    assert ai_tasks._run_async is outbox_dispatcher._run_async

    async def current_loop_id() -> int:
        return id(asyncio.get_running_loop())

    first_loop_id = outbox_dispatcher._run_async(current_loop_id())
    second_loop_id = outbox_dispatcher._run_async(current_loop_id())

    assert first_loop_id == second_loop_id


@pytest.mark.asyncio
async def test_dispatcher_confirms_events_after_idempotent_projection_request(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event_ids = [uuid4(), uuid4()]
    monkeypatch.setattr(outbox_dispatcher, "_claim_pending_events", AsyncMock(return_value=event_ids))
    record_delivery = AsyncMock()
    monkeypatch.setattr(outbox_dispatcher, "_record_delivery", record_delivery)
    monkeypatch.setattr(settings, "PUBLIC_INDEX_REVALIDATION_SECRET", "test-projection-secret")
    calls: list[tuple[str, dict[str, str]]] = []

    class FakeResponse:
        def raise_for_status(self) -> None:
            return None

    class FakeClient:
        def __init__(self, *, timeout: int) -> None:
            assert timeout == 10

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        async def post(self, url: str, *, headers: dict[str, str]) -> FakeResponse:
            calls.append((url, headers))
            return FakeResponse()

    monkeypatch.setattr(outbox_dispatcher.httpx, "AsyncClient", FakeClient)

    result = await outbox_dispatcher._dispatch_public_index_events()

    assert result == {"status": "processed", "events": 2}
    assert calls == [
        (
            settings.PUBLIC_INDEX_REVALIDATION_URL,
            {"Authorization": "Bearer test-projection-secret"},
        )
    ]
    record_delivery.assert_awaited_once_with(event_ids)


@pytest.mark.asyncio
async def test_dispatcher_schedules_retry_and_keeps_transport_message_private(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    event_ids = [uuid4()]
    monkeypatch.setattr(outbox_dispatcher, "_claim_pending_events", AsyncMock(return_value=event_ids))
    record_delivery = AsyncMock()
    monkeypatch.setattr(outbox_dispatcher, "_record_delivery", record_delivery)
    monkeypatch.setattr(settings, "PUBLIC_INDEX_REVALIDATION_SECRET", "test-projection-secret")

    class FakeClient:
        def __init__(self, *, timeout: int) -> None:
            assert timeout == 10

        async def __aenter__(self) -> "FakeClient":
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        async def post(self, _url: str, *, headers: dict[str, str]) -> None:
            assert headers["Authorization"] == "Bearer test-projection-secret"
            raise httpx.ConnectError("private transport details")

    monkeypatch.setattr(outbox_dispatcher.httpx, "AsyncClient", FakeClient)

    result = await outbox_dispatcher._dispatch_public_index_events()

    assert result == {"status": "retry_scheduled", "events": 1}
    error = record_delivery.await_args.kwargs["error"]
    assert "ConnectError" in error
    assert "private transport details" not in error
