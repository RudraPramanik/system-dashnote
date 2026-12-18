## ADDED Requirements

### Requirement: Trace context stays coherent across a streamed turn
For streamed AI responses (`/ai/chat/stream`, `/ai/agent/stream`), the active trace context MUST stay consistent from the start of the turn to its end, including while the server emits SSE keepalive comments for a quiet source. Opening and closing a trace or span during a streamed turn MUST NOT raise a context error, and observations opened later in the turn MUST attach to the correct parent. Time to first token MUST still be recorded on the generation observation when keepalives were emitted before the first token.

#### Scenario: Streamed chat turn completes without a context error
- **GIVEN** the API is running locally with tracing enabled or disabled
- **WHEN** a client completes `POST /ai/chat/stream` with a valid JWT
- **THEN** the stream ends with its normal metadata frame and `[DONE]`
- **AND** no "created in a different Context" error is logged for the turn

#### Scenario: Keepalives do not break parenting or time to first token
- **GIVEN** Langfuse is enabled
- **AND** the source is quiet long enough that at least one keepalive comment is emitted before the first token
- **WHEN** the turn streams tokens and finishes
- **THEN** `retrieval`, `context_building`, and `llm_generation` are children of the same root `rag.answer` observation
- **AND** `llm_generation` has a time-to-first-token value

### Requirement: Tracing context failures never reach the client
A failure while setting or restoring tracing context MUST NOT change the HTTP response, drop SSE frames, or end the stream early. Such failures MUST be recorded at debug level only.

#### Scenario: Context restore fails during a stream
- **GIVEN** a streamed turn whose tracing context cannot be restored on exit
- **WHEN** the turn finishes
- **THEN** the client still receives the remaining frames and `[DONE]`
- **AND** the root observation is still ended

### Requirement: Heartbeat wrapper preserves stream lifecycle semantics
The SSE keepalive mechanism MUST forward every source frame in order, emit `: keepalive` comments only when the source is quiet, and propagate source errors to the caller. When the client disconnects or the consumer stops early, the source MUST be cancelled and its cleanup (spans ended, resources released) MUST run.

#### Scenario: Frames are forwarded in order with keepalives interleaved
- **GIVEN** a source that pauses longer than the keepalive interval between frames
- **WHEN** the wrapper is consumed to completion
- **THEN** all source frames arrive in order and unmodified
- **AND** one or more `: keepalive` comments appear only during the pauses

#### Scenario: Consumer stops early
- **GIVEN** a source with a cleanup step that runs when it is closed
- **WHEN** the consumer stops iterating before the source finishes
- **THEN** the source is cancelled
- **AND** its cleanup step runs

#### Scenario: Source raises
- **GIVEN** a source that raises after yielding some frames
- **WHEN** the wrapper is consumed
- **THEN** the frames yielded before the error are delivered
- **AND** the error is raised to the consumer
