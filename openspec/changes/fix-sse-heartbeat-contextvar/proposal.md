## Why

Running `POST /ai/chat/stream` locally logs `<Token var=<ContextVar name='observability_trace_parent' ...> ...> was created in a different Context`. `iter_with_heartbeat` wraps every `source.__anext__()` in a new `asyncio.create_task`, and each task runs in its own copy of the context. `rag.stream_answer` opens `start_trace` / `rag_span` (which `ContextVar.set(...)`) in one task and closes them (`ContextVar.reset(token)`) in a later one, so `reset` raises `ValueError`. Beyond the noisy error, values set in one task are invisible to the next, so `current_parent()` and `mark_first_token()` (via `_active_generation`) can silently return `None` mid-stream, risking wrong time-to-first-token and span parenting.

## What Changes

- Change `iter_with_heartbeat` so the wrapped source async generator is always advanced from a single task (one context for its whole lifetime), while still emitting `: keepalive` SSE comments when the source is quiet.
- Preserve cancellation and client-disconnect behavior: closing the heartbeat iterator cancels the source task and lets the source generator's `finally` blocks run.
- Harden `observability.tracing` so a failed `ContextVar.reset` (in `start_trace` and `rag_span`) is swallowed and logged at debug level, consistent with the "tracing never raises" rule.
- Add regression tests for the heartbeat wrapper (single-context, keepalives, early close, source errors) and for tracing under a streamed RAG turn.
- No wire-format, route, or schema changes: SSE frames and `[DONE]` semantics are unchanged.

## Capabilities

### New Capabilities

<!-- None. -->

### Modified Capabilities

- `observability-langfuse`: add requirements that tracing context survives streamed turns (no cross-context reset error; `current_parent()` / time-to-first-token stay correct across SSE heartbeats) and that tracing context failures never surface to the client.

## Impact

- Code: `src/ai_routes/sse_heartbeat.py` (core fix), `src/observability/tracing.py` (reset guards).
- Callers (unchanged API): `src/ai_routes/chat.py`, `src/ai_routes/agent.py`.
- Tests: new `tests/ai_routes/test_sse_heartbeat.py` (or the existing tests layout equivalent); extend tracing tests.
- Out of scope: frontend citation/link behavior, Langfuse SDK usage, replacing ContextVars with explicit trace passing.
