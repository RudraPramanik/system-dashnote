## 1. Prompt

- [x] 1.1 Split the RAG system instruction in `src/ai/prompts/rag.py`: streaming text must be user-facing markdown and must not contain chunk ids, UUIDs, `[CHUNK:…]`, or `cited_chunk_ids`. Keep `[CHUNK:<id>]` in the hidden context payload.
- [x] 1.2 Keep the structured-output instruction able to fill `cited_chunk_ids` in the JSON field, and state that the `answer` string itself must not contain those tags.
- [x] 1.3 Point `stream_answer` at the streaming instruction and `answer()` at the structured one (`ContextBuilder` or the service, whichever assembles the messages).

## 2. Scrubber

- [x] 2.1 Add a stdlib scrubber that removes `[CHUNK:…]`, a closed `[cited_chunk_ids: …]`, and a trailing unclosed `cited_chunk_ids` dump, and tidies the whitespace those removals leave.
- [x] 2.2 Add a stateful stream filter that holds back from `[` until the span is either dropped as a tag or released as normal text, and flushes at end of stream.
- [x] 2.3 Run the filter on tokens yielded by `stream_answer`, persist the scrubbed text, and scrub `rag_answer.answer` in `answer()` before persist and response. Do not change how citations are chosen.

## 3. Tests

- [x] 3.1 Scrubber unit tests: inline `[CHUNK:<uuid>]`, trailing closed and unclosed `cited_chunk_ids`, ordinary brackets left alone, surrounding words preserved.
- [x] 3.2 Stream filter test: a tag split across tokens never appears in yielded frames, and the flushed text matches the persisted text.
- [x] 3.3 Prompt test: the streaming instruction forbids emitting the tags, and the context payload still contains `[CHUNK:`.

## 4. Verify

- [x] 4.1 Run `python -m pytest tests/ai -q` (plus the new test module).
- [ ] 4.2 Rebuild the API image and send one `/ai/chat/stream` question. The reply has no `[CHUNK:` and no `cited_chunk_ids`. The sources chips still appear. Reopening the thread shows the same clean text.
- [x] 4.3 Run `openspec validate hide-rag-chunk-tags --strict`.

