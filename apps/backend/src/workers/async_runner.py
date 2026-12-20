"""Run asynchronous worker code on one event loop per Celery child process."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any, TypeVar

T = TypeVar("T")
_worker_loop: asyncio.AbstractEventLoop | None = None


def run_async(coro: Coroutine[Any, Any, T]) -> T:
    """Keep pooled async clients and DB connections on their owning loop.

    Celery's prefork pool executes tasks serially in each child process. Reusing
    that child's loop avoids handing pooled async SQLAlchemy connections between
    the temporary loops created by ``asyncio.run`` or ``new_event_loop``.
    """
    global _worker_loop
    if _worker_loop is None or _worker_loop.is_closed():
        _worker_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(_worker_loop)
    return _worker_loop.run_until_complete(coro)
