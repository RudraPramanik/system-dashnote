## Why

An uploaded PDF can sit in the ARQ file pipeline forever: `pypdf` extraction has no page deadline, and `litellm.aembedding` has no wall clock, so a large or pathological PDF never reaches `files_chunks`. Chat (`/ai/chat*`) and the agent (`/ai/agent*` via `search_notes`) already search that collection; they stay empty while the job hangs. `FileResponse` has no terminal indexing state, so a failed or empty extract looks the same as work still running (`docs/documentation/lld.md` §4.11, `docs/documentation/ai.md` file ingest).

## What Changes

- PDF text extraction MUST finish or fail inside a page budget and a killable deadline. A parse that does not return MUST NOT pin a worker thread across retries.
- Embedding of extracted file text MUST apply a per-batch wall clock. Successful batches MUST be cached before the next batch so an ARQ retry resumes. The Qdrant upsert MUST happen only after the bounded embed, still through `FileVectorIndexer` into `files_chunks`.
- A file ingest MUST end in a terminal state: `ready` when vectors are written, or `failed` with a short reason (empty/scanned text, parse timeout, embed timeout, Qdrant or AI disabled). It MUST NOT remain pending after the worker has given up.
- `FileResponse` (detail and list) MUST expose `indexing_status` and a nullable `indexing_error` so clients can stop waiting. `extracted_text`, `summary`, and `tags` stay as they are.
- The frontend developer guide MUST describe the new file field. Notes keep the existing lag copy until OpenAPI lists the same field on notes.
- Assumption: text PDFs are the success path. Scanned or image-only PDFs fail fast with `no_text`. OCR is out of scope.

## Capabilities

### New Capabilities

- `file-indexing`: Bound the upload → extract → embed → `files_chunks` worker path so a PDF reaches `ready` or `failed`, and a `ready` text file is what existing RAG and the agent already retrieve.

### Modified Capabilities

- `files`: File JSON gains `indexing_status` and `indexing_error`. Ingest progress is no longer inferred only from `extracted_text` / `summary` / `tags`.
- `frontend-developer-guide`: Once OpenAPI lists `indexing_status` on files, the guide MUST tell clients to wait on that field and MUST NOT treat a missing note field as the file rule.

## Impact

- Code: `src/shared/utils/parsers.py` (PDF bounds), `src/worker/automation/tasks.py` (`handle_file_uploaded`, `index_file_chunks`), `src/ai/embeddings/litellm_provider.py` and `src/ai/workflows/pipeline.py` (batch deadline and per-batch cache), `src/files` model, schemas, router. Qdrant writes stay on `FileVectorIndexer` / `WorkspaceFileVectorIndex`. Search stays on `WorkspaceVectorSearch`. No new chat or agent route.
- API: additive fields on `FileResponse`. Upload HTTP still returns after bytes are stored; indexing remains async. Tenancy and file RBAC are unchanged; status updates stay filtered by `workspace_id`.
- Data: Alembic columns on `files` for status and error. No backfill of rows already stuck without vectors; re-upload is the recovery for those.
- Dependencies: Qdrant and the embedding provider stay soft. Postgres and Redis stay hard for `/health`. Disabled AI or unreachable Qdrant ends the file as `failed` (or skips embedding without leaving `pending`), and MUST NOT fail the upload request or block API/worker boot.
- Docs: `docs/documentation/frontendguide.md` (and the guide spec) for the new file field. `docs/documentation/lld.md` §4.11 / `ai.md` only if the pipeline description would otherwise stay wrong.
- Non-goals: OCR; collapsing `/ai/chat*` into `/ai/agent*`; a second retrieval stack; bypassing vector wrappers; note `indexing_status`; changing embedding dimension; historical reindex; the DashNotes Next.js app (separate repo).
