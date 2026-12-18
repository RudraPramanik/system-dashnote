## Context

See proposal.md - Why. Current state:

- One system prompt (`RAG_SYSTEM_INSTRUCTION`) serves both paths. Rule 4 tells the model to fill `cited_chunk_ids` from `[CHUNK:{id}]` tags. Context lines are `[CHUNK:<uuid>] (from: <title>)`.
- `POST /ai/chat` uses `response_format=RAGAnswer`, so ids normally stay in the JSON field. The `answer` string can still contain tags, and a JSON parse failure returns the raw body as the answer.
- `POST /ai/chat/stream` does not use that schema. Tokens are forwarded as the model emits them, then persisted verbatim. The model copies the tags and appends a `[cited_chunk_ids: …]` line. Stream citations are the top retrieved chunks, not ids parsed from the text.
- `src/ai/prompts/rag.py` may import only pydantic and stdlib.

## Goals / Non-Goals

**Goals:**
- No internal tag in any token the client sees, in the persisted stream answer, or in the non-streaming `answer` field.
- Prompt stops inviting the leak on the streaming path.
- Citation metadata behavior stays as it is.

**Non-Goals:**
- Turning tags into inline links.
- Rewriting rows already in `ai_messages`.
- Changing which chunks become citations.
- Frontend display scrubbing (that would be a separate change in the frontend repo).

## Decisions

**1. Two instructions, one context format.**
Keep `[CHUNK:<id>]` inside the untrusted context so the non-streaming schema can still ask for `cited_chunk_ids`. Add a streaming instruction that the answer is user-facing markdown and must not contain chunk ids, UUIDs, `[CHUNK:…]`, or `cited_chunk_ids`. The structured-output instruction keeps rule 4 for the JSON field only, and states that the `answer` string itself must not contain those tags.

- Alternative: delete `[CHUNK:]` from the context and use numbered sources. Rejected for this change. It would also change how non-streaming citations are chosen.
- Alternative: prompt change only. Rejected. The sample answer shows the model copies tags even when they are framing, so a scrubber is required.

**2. One pure scrubber, applied in three places.**
A stdlib function removes, repeatedly until stable:
- `[CHUNK:` … `]` (id inside, no nested brackets)
- a `[cited_chunk_ids:` … `]` block
- a trailing unclosed `[cited_chunk_ids:` … to end of string

It collapses the whitespace left behind (space before a removed tag, blank lines left by a removed trailing dump) without joining paragraphs. `answer()` scrubs `rag_answer.answer` before persist and before the response. `stream_answer()` persists the scrubbed full text.

**3. Stateful holdback on the token stream.**
Do not scrub each token in isolation. A small filter holds characters back once it sees `[` and yields them only when the span is clearly not a tag (the hold is longer than `[CHUNK:` and `[cited_chunk_ids:` and the next character diverges) or when the tag closes and is dropped. Flush the hold at the end of the stream, then run the full-string scrubber once more so a truncated `cited_chunk_ids` dump at the end is removed from the last frame and from the persisted text. The extra end flush is the only case where a previously yielded frame is not the final stored text. The last yielded frame MUST already have that dump removed, so the client and the database match.

- Alternative: buffer the whole answer, scrub, then send one frame. Rejected. It drops streaming and time-to-first-token.
- Alternative: scrub only in the frontend. Rejected. Persisted history and any non-browser client would keep the tags.

**4. Citations stay on metadata.**
The scrubber does not feed `cited_chunk_ids`. Streaming keeps "top retrieved chunks become citations." Non-streaming keeps mapping the structured field against the retrieved set.

## Risks / Trade-offs

- [A real sentence contains the literal `[CHUNK:` or `cited_chunk_ids`] → the scrubber would remove it. Acceptable. Those strings are internal, not note content we expect users to ask for. The holdback yields ordinary brackets (`[1]`, `[note]`) as soon as they diverge from the two prefixes.
- [Holdback adds a few characters of latency at each `[`] → bounded by the longer prefix. Not a full token of delay in the common case.
- [Model uses a new shape, e.g. `Chunk ID: uuid`] → prompt forbids it. The scrubber only promises the two patterns in the spec. Extend the scrubber if a new shape shows up in traces.
- [Old threads still show tags] → called out as a non-goal. Say so when this ships.

## Migration Plan

Code only. No migration. Deploy with the API image rebuild (`docker compose up -d --build api`), same as the heartbeat fix. Rollback by reverting the prompt and scrubber.
