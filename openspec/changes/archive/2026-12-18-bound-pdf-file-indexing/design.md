## Context

See proposal.md for why PDF ingest never reaches `files_chunks`. Today the API stores bytes and emits `FileUploadedEvent`. The ARQ worker (`handle_file_uploaded`) downloads via `get_storage()`, runs `FileParsingEngine` on the default thread pool, saves `extracted_text`, and enqueues `index_file_chunks` plus `generate_file_metadata`. Embedding goes through `EmbeddingPipeline` and `LiteLLMEmbeddingProvider.aembedding` with retries and no wall clock. Cache rows are written only after every batch returns. Upsert is `FileVectorIndexer` → `files_chunks`. Chat and the agent already search that collection through `WorkspaceVectorSearch`. `job_timeout` is 300s and does not kill a stuck parser thread. `files.indexing_status` does not exist; existing rows must stay distinguishable from new in-progress work.

## Goals / Non-Goals

**Goals:**

- One child process per PDF extraction, killed when the deadline hits, so the worker can index the next file.
- Per-batch embedding deadline and cache flush inside the existing `EmbeddingPipeline`, then the same `FileVectorIndexer` upsert.
- Worker-owned terminal status on `files`, readable on the current file JSON.

**Non-Goals:**

- OCR, a second RAG stack, note `indexing_status`, embedding-dimension changes, backfill of stuck rows, DashNotes UI code.

## Decisions

### 1. Kill the parser as a process, not a thread

PDF extraction runs in a fresh child process. The worker waits up to `PDF_PARSE_TIMEOUT_SECONDS`, then kills the child and marks the file `failed` / `parse_timeout` without re-raising. Between pages the child stops at `PDF_MAX_PAGES`. A thread in `run_in_executor` cannot be killed, so ARQ cancellation would leak hung `pypdf` calls until the pool is full.

Alternative: `asyncio.wait_for` around the existing executor. Rejected because cancellation does not stop the thread. Alternative: a long-lived process pool. Rejected because a killed worker inside a pool is harder to reset than one process per upload.

The API process does not parse. Only the ARQ worker does.

### 2. Bound embedding in the existing pipeline

`LiteLLMEmbeddingProvider.embed_texts` wraps each batch in `asyncio.wait_for` (`EMBEDDING_BATCH_TIMEOUT_SECONDS`) and passes a LiteLLM `timeout` as well. Chat already showed a provider timeout alone may not abort. `EmbeddingPipeline` writes the Redis cache after each successful batch, not after the full list. Note jobs share this path; they do not gain an `indexing_status`. File upserts stay on `FileVectorIndexer` into `files_chunks` (`QDRANT_FILES_COLLECTION`). Notes stay on `notes_chunks`.

Text sent to the file embed is truncated to `FILE_INDEX_MAX_CHARS` (default 80_000) so one attempt fits inside the 300s job timeout: about three batches at a 20s wall clock, plus upsert. The parser's 500_000 character safety cap stays. A prefix that upserts is `ready`. The unread tail is not a second job.

`index_file_chunks` may re-raise a retryable embed timeout only when `job_try` is below `max_tries` (2). The last attempt sets `failed` / `embed_timeout` and returns. Cached batches make the second try skip completed chunks. Parse timeouts, empty text, auth failures, and a disabled vector store do not re-raise.

### 3. Status lives on the file row and is worker-owned

Alembic adds nullable `indexing_status` and `indexing_error` on `files` with no server default, so existing rows stay null (legacy lag). `files` create sets `pending` in application code. The worker is the only writer after that:

| Moment | Status | Error |
|---|---|---|
| Upload row created | `pending` | null |
| Extract starts | `extracting` | null |
| Embed job starts | `embedding` | null |
| Upsert succeeded | `ready` | null |
| Terminal failure | `failed` | reason code from the files spec |

`generate_file_metadata` MUST NOT write these columns. Summary and tags may arrive after `ready`. Every update filters `id` and `workspace_id`. AI disabled → `ai_unavailable`. Qdrant disabled or upsert failure that will not be retried → `vector_store_unavailable`. Empty extract → `no_text` and no embed enqueue.

`FileResponse` on list and detail includes both fields. List still omits `extracted_text`.

### 4. Settings are append-only

Add `PDF_MAX_PAGES` (30), `PDF_PARSE_TIMEOUT_SECONDS` (45), `FILE_INDEX_MAX_CHARS` (80000), `EMBEDDING_BATCH_TIMEOUT_SECONDS` (20) to `settings` and the env example. Compose changes only if a service lists env vars one by one; an `env_file` does not need new keys. No new Python dependency. No Qdrant schema change. No embedding dimension change.

### 5. Docs follow the API

`docs/documentation/frontendguide.md` matches the modified frontend-developer-guide spec: files use the enum; null and notes keep lag copy; Chat and agent stay separate and do not take `workspace_id` from the client. Adjust `lld.md` §4.11 and `ai.md` only where they still describe an unbounded extract → embed fan-out. On archive, replace the `files` purpose sentence that says clients see progress without an `indexing_status` column.

## Risks / Trade-offs

- [Ready covers a prefix, not a long PDF] → Page and character caps are settings; the tail is not indexed. Prefer a finished prefix over a job that never upserts.
- [Child-process spawn cost and Windows spawn] → One short-lived process per PDF. Tests drive the deadline wrapper with a stub callable so they do not need a hung PDF.
- [Second ARQ try still running when the first child is killed] → Parse failures do not re-raise, so a timeout does not start another child for the same file.
- [Null legacy rows look "done" to a client that only checks non-failed] → Guide spec: null keeps lag copy; only `ready` means vectors were written by this pipeline.
- [Shared embed wall clock can fail a note job that used to hang instead] → The note task already returns a failed `IndexingResult` on provider errors. A timeout becomes that failure instead of an infinite job. Note HTTP create stays async.

## Migration Plan

1. Alembic upgrade (nullable columns, no default, no backfill).
2. Deploy API and worker together. Old workers ignore the new columns; new API code expects them, so migrate before the new processes serve traffic.
3. Rollback of the app is safe while the columns remain. Downgrade drops the two columns. In-flight `pending` rows from the new code would freeze if an old worker picks them up; drain the file queue or re-upload after rollback.
4. Files already stuck without vectors stay stuck. Re-upload is the recovery.

## Open Questions

None that change the specs or the task split. Cap numbers above are the defaults; operators can raise them in env without a code change.
