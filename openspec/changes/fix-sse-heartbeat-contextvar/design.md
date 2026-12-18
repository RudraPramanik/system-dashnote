## Context

See proposal.md - Why. Current state:

- `ai_routes/sse_heartbeat.iter_with_heartbeat` creates a new `asyncio.Task` per `source.__anext__()` so it can `asyncio.wait(..., timeout=interval)` and emit keepalives. Each task runs in a copy of the context taken at task creation.
- `observability.tracing` stores the active handle in `ContextVar`s (`_current_parent`, `_active_generation`) using `set()` / `reset(token)` inside `start_trace` and `rag_span`.
- In `/ai/chat/stream`, `rag.stream_answer` (which holds `async with rag_trace(...)` across yields) is the source wrapped by the heartbeat, so set and reset happen in different tasks. In `/ai/agent/stream`, `start_trace` is outside the heartbeat, but spans opened inside `_sse_frames` (e.g. the generation span) have the same issue.
- Python's `ContextVar.reset` requires the token's originating context; writes in one task are not visible in sibling tasks.

## Goals / Non-Goals

**Goals:**
- One context for the lifetime of each source generator, so existing `ContextVar` usage is correct without touching callers.
- Keep keepalive behavior, frame ordering, error propagation, and cancellation semantics.
- Make tracing robust: a context bookkeeping failure never reaches the client.

**Non-Goals:**
- Replacing `ContextVar`s with explicit trace passing.
- Changing SSE payloads, route signatures, or Langfuse export behavior.
- Frontend changes.

## Decisions

**1. Run the source in a single producer task; consumer reads from a queue.**
`iter_with_heartbeat` starts one task that does `async for item in source: await queue.put(item)` (then a sentinel / the raised exception). The consumer loop does `await asyncio.wait_for(queue.get(), interval)`; on timeout it yields `SSE_KEEPALIVE`. Because the producer is one task, the source generator runs entirely in one context.

- Alternative: keep per-item tasks but copy/propagate context manually (`contextvars.copy_context().run`). Rejected: still creates N contexts; `reset` would still fail, and propagating writes back is not supported.
- Alternative: a single `__anext__` task reused until it completes (no new task while one is pending) - doesn't help because each completed item starts a new task.
- Alternative: drop the heartbeat wrapper and rely on nginx timeouts. Rejected: keepalives are an intentional production behavior.

**2. Bounded queue (size 1) for backpressure.**
`asyncio.Queue(maxsize=1)` so a slow client does not let the producer buffer unboundedly; matches the old one-item-at-a-time pull semantics closely.

**3. Errors and end-of-stream travel through the queue.**
The producer wraps the loop in `try/except BaseException` (excluding cancellation) and enqueues an error marker; the consumer re-raises it. A sentinel marks normal completion. `GeneratorExit` / `CancelledError` handling stays in the consumer `finally`.

**4. Cancellation and cleanup in `finally`.**
On consumer exit (disconnect, early break, error): cancel the producer task, `await` it suppressing `CancelledError`, then `aclose()` the source if it has not been closed. Cancelling the producer throws `CancelledError` into the source at its current `await`, so `finally` blocks (`start_trace`, `rag_span`) run in the same context in which they were entered.

**5. Defensive reset in tracing.**
In `start_trace` and `rag_span`, wrap `_current_parent.reset(token)` / `_active_generation.reset(gen_token)` in `try/except ValueError` and log at debug. This follows the module's "never raises" contract and protects against other cross-context callers in future.

## Risks / Trade-offs

- [Producer task outlives the consumer on abrupt shutdown] → `finally` always cancels and awaits it; add a test for early-close cleanup.
- [Producer inherits the request task's context at creation, including later-mutated values] → acceptable; the source previously started in a copy of the same context. `agent.py` sets `db_session_var` / harness before the heartbeat starts, so they are copied into the producer context.
- [Exception type or traceback differences] → re-raise the original exception object from the queue; tests assert type and message.
- [Behavior with `asyncio.wait_for` timeout cancelling `queue.get()`] → `queue.get()` is cancellation-safe; no item is lost on timeout.
- [Debug-level swallowing could hide future misuse] → the heartbeat fix addresses the real cause; the guard is only a safety net and tests assert no error in the happy path.

## Migration Plan

Code-only change, no config or data migration. Deploy normally. Rollback by reverting `sse_heartbeat.py` and `tracing.py`.
