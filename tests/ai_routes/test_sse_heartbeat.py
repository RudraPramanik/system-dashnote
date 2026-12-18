"""Tests for SSE heartbeat wrapper: single context, keepalives, lifecycle."""
from __future__ import annotations

import asyncio
from typing import Any, AsyncIterator

import pytest

from ai_routes.sse_heartbeat import SSE_KEEPALIVE, iter_with_heartbeat
from observability.tracing import (
    current_parent,
    mark_first_token,
    rag_span,
    rag_trace,
)

INTERVAL = 0.02
PAUSE = 0.07  # > INTERVAL so at least one keepalive is emitted


async def _collect(it: AsyncIterator[Any]) -> list[Any]:
    return [x async for x in it]


async def test_forwards_frames_in_order_with_keepalives_only_in_pauses() -> None:
    async def source() -> AsyncIterator[str]:
        yield "a"
        await asyncio.sleep(PAUSE)
        yield "b"
        yield "c"

    frames = await _collect(iter_with_heartbeat(source(), interval=INTERVAL))

    assert [f for f in frames if f != SSE_KEEPALIVE] == ["a", "b", "c"]
    assert SSE_KEEPALIVE in frames
    # No keepalive before the first frame or between b and c (no pause there).
    assert frames[0] == "a"
    assert frames[-2:] == ["b", "c"]


async def test_trace_context_survives_keepalives_without_context_error() -> None:
    seen_parents: list[Any] = []

    async def source() -> AsyncIterator[str]:
        async with rag_trace("rag.answer", {"workspace_id": "w", "thread_id": "t"}) as trace:
            seen_parents.append(current_parent())
            yield "one"
            await asyncio.sleep(PAUSE)
            seen_parents.append(current_parent())
            async with rag_span(trace, "llm_generation", {"model": "m"}):
                await asyncio.sleep(PAUSE)
                mark_first_token()
                yield "two"
                seen_parents.append(current_parent())
            seen_parents.append(current_parent())
            yield "three"

    errors: list[BaseException] = []
    frames: list[Any] = []
    try:
        frames = await _collect(iter_with_heartbeat(source(), interval=INTERVAL))
    except ValueError as exc:  # "was created in a different Context"
        errors.append(exc)

    assert errors == []
    assert [f for f in frames if f != SSE_KEEPALIVE] == ["one", "two", "three"]
    assert SSE_KEEPALIVE in frames
    assert len(seen_parents) == 4
    assert all(p is seen_parents[0] for p in seen_parents)


async def test_consumer_stops_early_cancels_source_and_runs_cleanup() -> None:
    cleaned = asyncio.Event()

    async def source() -> AsyncIterator[str]:
        try:
            yield "first"
            await asyncio.sleep(10)
            yield "never"
        finally:
            cleaned.set()

    gen = iter_with_heartbeat(source(), interval=INTERVAL)
    first = await gen.__anext__()
    assert first == "first"
    await gen.aclose()

    assert cleaned.is_set()


async def test_source_error_after_frames_is_raised_to_consumer() -> None:
    async def source() -> AsyncIterator[str]:
        yield "x"
        await asyncio.sleep(PAUSE)
        raise RuntimeError("boom")

    received: list[Any] = []
    with pytest.raises(RuntimeError, match="boom"):
        async for frame in iter_with_heartbeat(source(), interval=INTERVAL):
            received.append(frame)

    assert [f for f in received if f != SSE_KEEPALIVE] == ["x"]


async def test_empty_source_completes() -> None:
    async def source() -> AsyncIterator[str]:
        return
        yield  # pragma: no cover

    assert await _collect(iter_with_heartbeat(source(), interval=INTERVAL)) == []


class _Obs:
    def __init__(self, name: str) -> None:
        self.name = name
        self.id = f"id-{name}"
        self.trace_id = "trace-1"
        self.children: list[_Obs] = []
        self.completion_start_time: object | None = None
        self.ended = False

    def start_observation(self, name: str, **kwargs: Any) -> "_Obs":
        child = _Obs(name)
        self.children.append(child)
        return child

    def update(self, **kwargs: Any) -> None:
        if "completion_start_time" in kwargs:
            self.completion_start_time = kwargs["completion_start_time"]

    def update_trace(self, **kwargs: Any) -> None:
        return None

    def end(self) -> None:
        self.ended = True


class _Client:
    def __init__(self) -> None:
        self.root: _Obs | None = None

    def start_observation(self, name: str, **kwargs: Any) -> _Obs:
        self.root = _Obs(name)
        return self.root

    def flush(self) -> None:
        return None


async def test_first_token_recorded_when_keepalive_precedes_it() -> None:
    from unittest.mock import patch

    client = _Client()

    async def source() -> AsyncIterator[str]:
        async with rag_trace("rag.answer", {"workspace_id": "w"}) as trace:
            async with rag_span(trace, "retrieval", {}):
                await asyncio.sleep(PAUSE)
            async with rag_span(trace, "llm_generation", {"model": "m"}):
                await asyncio.sleep(PAUSE)
                mark_first_token()  # resolved via ContextVar after keepalives
                yield "token"

    with patch("observability.tracing.get_langfuse_client", return_value=client):
        frames = await _collect(iter_with_heartbeat(source(), interval=INTERVAL))

    assert SSE_KEEPALIVE in frames
    assert client.root is not None and client.root.ended
    gen = next(c for c in client.root.children if c.name == "llm_generation")
    assert gen.completion_start_time is not None
    assert {c.name for c in client.root.children} == {"retrieval", "llm_generation"}
