## 1. Reproduce

- [x] 1.1 Add a failing test in `tests/ai_routes/test_sse_heartbeat.py` that wraps a source using `start_trace` / `rag_span` with a short `interval` and a quiet source, and asserts no `ValueError` and a consistent `current_parent()` across yields
- [x] 1.2 Confirm the test fails against the current per-item-task implementation

## 2. Heartbeat fix

- [x] 2.1 Rewrite `iter_with_heartbeat` in `src/ai_routes/sse_heartbeat.py` to drive the source from a single producer task feeding a size-1 `asyncio.Queue`, with the consumer emitting `SSE_KEEPALIVE` on `wait_for` timeout
- [x] 2.2 Propagate source exceptions through the queue and re-raise the original exception in the consumer; use a sentinel for normal completion
- [x] 2.3 In `finally`, cancel and await the producer, then `aclose()` the source so span/trace cleanup runs in the original context
- [x] 2.4 Keep the public signature and constants (`SSE_HEARTBEAT_INTERVAL_SECONDS`, `SSE_KEEPALIVE`) unchanged; verify `chat.py` and `agent.py` callers need no edits

## 3. Tracing hardening

- [x] 3.1 In `src/observability/tracing.py`, guard `_current_parent.reset(token)` in `start_trace` and `_active_generation.reset(gen_token)` in `rag_span` with `try/except ValueError` and a debug log
- [x] 3.2 Add tests in `tests/observability/test_tracing.py` that a reset from a foreign context does not raise and the root observation is still ended

## 4. Heartbeat tests

- [x] 4.1 Frames forwarded in order and unmodified; keepalives only during pauses
- [x] 4.2 Early consumer stop cancels the source and runs its cleanup
- [x] 4.3 Source exception delivered after prior frames
- [x] 4.4 Time to first token recorded when a keepalive precedes the first token (mark_first_token sees the active generation)

## 5. Verify

- [x] 5.1 Run `python -m pytest tests/ai_routes tests/observability tests/ai -q`
- [ ] 5.2 Run the stack locally, call `POST /ai/chat/stream` and `POST /ai/agent/stream`, and confirm no "different Context" error in logs and normal `[DONE]` termination
- [ ] 5.3 If Langfuse is configured locally, confirm `retrieval`, `context_building`, and `llm_generation` appear under one `rag.answer` trace with time to first token set
- [x] 5.4 Run `openspec validate fix-sse-heartbeat-contextvar --strict`

