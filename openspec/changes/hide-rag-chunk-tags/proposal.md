## Why

Streamed RAG answers show the model's internal bookkeeping to the user. The system prompt tells the model to copy `[CHUNK:<uuid>]` tags and to fill `cited_chunk_ids`, and `/ai/chat/stream` has no structured-output channel, so both leak into the markdown the user reads (for example `[CHUNK:3c3a9b4f-…]` after each sentence, plus a trailing `[cited_chunk_ids: …]` line). That text is also what gets stored on the thread, so reopening the chat shows it again. Sources already travel separately on the SSE `metadata` citations.

## What Changes

- User-visible RAG answers (streamed tokens, the persisted assistant message, and the non-streaming `answer` field) MUST NOT contain `[CHUNK:…]` tags or a `cited_chunk_ids` dump.
- The streaming prompt MUST stop asking the model to write chunk ids into the answer. Chunk ids stay in the hidden context so the non-streaming structured field can still name them.
- A server-side scrubber MUST remove those patterns even when the model ignores the prompt, including when a tag is split across stream tokens, so the user never sees a partial tag. The same scrubbed text is what gets persisted.
- Citation chips are unchanged: streaming still attaches sources from retrieved chunks on the `metadata` event, not by parsing the answer text. Inline tags are removed, not turned into links.
- Messages already stored with these tags are left as-is. Cleaning them on display is a frontend follow-up, not this change.

## Capabilities

### New Capabilities

<!-- None. -->

### Modified Capabilities

- `rag-retrieval`: add a requirement that user-visible RAG answer text omits internal chunk tags and `cited_chunk_ids`, while citation metadata is unchanged.

## Impact

- Code: `src/ai/prompts/rag.py` (streaming vs structured instructions), a small scrubber used by `src/ai/services/rag_service.py` on both `answer()` and `stream_answer()`.
- API: no new fields. SSE `token` frames and persisted `content` stop carrying those tags. `metadata.citations` is unchanged.
- Tests: prompt and scrubber unit tests; a stream test that a split `[CHUNK:…]` never appears in yielded tokens and is absent from the persisted answer.
- Out of scope: clickable inline citations, rewriting old `ai_messages` rows, the agent transcript (it never persists turns), frontend rendering.
