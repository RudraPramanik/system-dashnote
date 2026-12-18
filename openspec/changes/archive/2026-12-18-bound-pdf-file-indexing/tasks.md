## 1. File contract and migration

- [x] 1.1 Add nullable `indexing_status` and `indexing_error` on the `files` model with no server default, and an Alembic migration that does not backfill existing rows.
- [x] 1.2 Append `PDF_MAX_PAGES` (30), `PDF_PARSE_TIMEOUT_SECONDS` (45), `FILE_INDEX_MAX_CHARS` (80000), and `EMBEDDING_BATCH_TIMEOUT_SECONDS` (20) to settings and `.env.example`. Touch Compose only if a service lists env vars individually.
- [x] 1.3 Set `indexing_status` to `pending` when a new file row is created. Leave pre-existing rows null.

## 2. API

- [x] 2.1 Add `indexing_status` and `indexing_error` to `FileResponse` for detail and list. Keep list `extracted_text` null or omitted.
- [x] 2.2 Keep existing file RBAC on those reads: owner and admin any file in the workspace; a member only non-private files and files they created. Status updates are not an API write.

## 3. Extraction bound

- [x] 3.1 Run PDF extraction in a one-shot child process. Stop at `PDF_MAX_PAGES`. On `PDF_PARSE_TIMEOUT_SECONDS`, kill the child and return a parse-timeout outcome. Do not use the default thread pool.
- [x] 3.2 Map an empty extract to `no_text` and a raised parse error to `parse_failed`. Do not call OCR.

## 4. Embedding bound

- [x] 4.1 Wrap each `aembedding` batch in `asyncio.wait_for` using `EMBEDDING_BATCH_TIMEOUT_SECONDS`, and pass a LiteLLM timeout as well.
- [x] 4.2 Flush the embedding cache after each successful batch inside `EmbeddingPipeline` so a later attempt does not resend those chunks. Truncate file text to `FILE_INDEX_MAX_CHARS` before embed. Upsert file vectors only through `FileVectorIndexer` into `files_chunks`.

## 5. Worker

- [x] 5.1 In `handle_file_uploaded`, move status `extracting` → terminal `failed` (`parse_timeout`, `parse_failed`, `no_text`, `ai_unavailable`, `vector_store_unavailable`) or enqueue embed only after non-empty text when AI and Qdrant are enabled. Do not re-raise parse or empty-text failures. Do not fail the upload HTTP path. Filter updates by file id and `workspace_id`.
- [x] 5.2 In `index_file_chunks`, set `embedding`, then `ready` with a null error after upsert. Re-raise a retryable embed timeout only when `job_try` is below `max_tries` (2). On the last attempt set `failed` / `embed_timeout` and return. A vector-store failure that will not be retried sets `vector_store_unavailable`.
- [x] 5.3 Keep `generate_file_metadata` from writing `indexing_status` or `indexing_error`. Register the file index function with `max_tries` 2.

## 6. Docs

- [x] 6.1 Update `docs/documentation/frontendguide.md` so files follow `indexing_status` (refetch until `ready` or `failed`; null and notes keep the short lag copy; Chat and agent stay separate and do not take `workspace_id` from the client).
- [x] 6.2 Adjust `docs/documentation/lld.md` §4.11 and `docs/documentation/ai.md` only where they still describe unbounded PDF extract and embed.

## 7. Tests

- [x] 7.1 Extend `tests/files/test_file_response_fields.py` and `tests/files/test_permissions.py`: list and detail expose the new fields, list still hides `extracted_text`, a legacy null stays null, and a member cannot read another member's private file status.
- [x] 7.2 Extend `tests/shared/test_parsers.py`: a stub that does not return is killed at the deadline, and a following small extract still completes. Empty PDF maps to no text. No live provider.
- [x] 7.3 Add a pipeline test that a timed-out batch aborts and a second run does not re-embed chunks cached from a successful batch. Assert file points are the files collection, not `notes_chunks`.
- [x] 7.4 Extend `tests/worker/test_automation_llm_tasks.py` (or a sibling module): scanned extract → `failed` / `no_text` and no embed enqueue; successful upsert → `ready`; last embed timeout → `failed` / `embed_timeout`; AI disabled and Qdrant down → terminal failed without taking down health's Postgres/Redis meaning. Metadata save does not change indexing status.
- [x] 7.5 Run `python -m pytest tests/files tests/shared/test_parsers.py tests/worker tests/ai/test_workspace_vector_search.py -q` and `openspec validate bound-pdf-file-indexing --strict`.
