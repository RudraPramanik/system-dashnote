"""SSE comment heartbeats so nginx does not drop a quiet AI stream."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any, TypeVar

T = TypeVar("T")

SSE_HEARTBEAT_INTERVAL_SECONDS = 15.0
SSE_KEEPALIVE = ": keepalive\n\n"

_ITEM = "item"
_DONE = "done"
_ERROR = "error"


async def iter_with_heartbeat(
    source: AsyncIterator[T],
    *,
    interval: float = SSE_HEARTBEAT_INTERVAL_SECONDS,
) -> AsyncIterator[T | str]:
    """Yield source items, inserting SSE comments when the source is quiet.

    The source is driven from ONE producer task for its whole lifetime, so any
    ``ContextVar`` set/reset inside it (e.g. tracing ``start_trace`` held across
    yields) always happens in the same context. Per-item tasks would each get a
    copy of the context and break ``ContextVar.reset``.
    """
    queue: asyncio.Queue[tuple[str, Any]] = asyncio.Queue(maxsize=1)

    async def _produce() -> None:
        try:
            while True:
                try:
                    item = await source.__anext__()
                except StopAsyncIteration:
                    await queue.put((_DONE, None))
                    return
                await queue.put((_ITEM, item))
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # delivered to the consumer, re-raised there
            await queue.put((_ERROR, exc))
        finally:
            # Close the source in the task (and context) that ran it so its
            # finally blocks (spans/traces) unwind where they were opened.
            aclose = getattr(source, "aclose", None)
            if callable(aclose):
                try:
                    await aclose()
                except (Exception, asyncio.CancelledError):
                    pass

    producer = asyncio.create_task(_produce())
    getter: asyncio.Task[tuple[str, Any]] | None = None
    try:
        while True:
            if getter is None:
                getter = asyncio.create_task(queue.get())
            done, _ = await asyncio.wait({getter}, timeout=interval)
            if not done:
                yield SSE_KEEPALIVE
                continue
            kind, payload = getter.result()
            getter = None
            if kind == _ITEM:
                yield payload
            elif kind == _DONE:
                return
            else:
                raise payload
    finally:
        if getter is not None and not getter.done():
            getter.cancel()
        if not producer.done():
            producer.cancel()
        try:
            await producer
        except (Exception, asyncio.CancelledError):
            pass
