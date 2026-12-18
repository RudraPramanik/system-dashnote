## Context

Production preview of `oldmansea.pdf` shows `Unauthorized SigV2 authorization is not supported. Please use SigV4 instead.` `src/core/storage/client.py` builds the S3 client with endpoint, keys, and `use_ssl` only. `presigned_url` uses boto `generate_presigned_url` for `get_object`. R2 and MinIO share `_S3CompatibleStorageBackend`. The worker downloads with `get_object`, which is a different path from the browser URL.

Chat and the agent already search `files_chunks` through `WorkspaceVectorSearch` with the JWT `workspace_id`. The live question about that PDF returned the empty-retrieval sentence and cited notes. A preview failure does not prove the chunks are missing. A file that never reaches `ready`, or whose chunks are not returned for matching text, cannot be used. The Next.js badge that hides `ready` and `failed` is the DashNotes change `use-file-indexing-status`.

## Goals / Non-Goals

**Goals:**

- Presign remote object GET URLs with Signature Version 4 so the file page can load the PDF.
- Keep worker download on `get_storage().download`.
- Make a text PDF that the worker can extract reach `ready` and be returnable by existing Chat and agent search for matching text.
- Leave scanned PDFs as `failed` / `no_text`.

**Non-Goals:**

- OCR, a new embedding dimension, a second vector store, or a client-supplied `file_id` filter.
- Collapsing `/ai/chat*` and `/ai/agent*`.
- Backfilling rows that are already stuck. Re-upload is the path for those files.
- Editing the Next.js status enum.

## Decisions

### Decision: Set SigV4 on the shared S3 client

Add `botocore.config.Config(signature_version="s3v4")` to `_client_kwargs`. For `STORAGE_BACKEND=r2`, set `region_name` to `auto`. MinIO keeps working with SigV4. Local storage does not use this client. Do not put the account secret in the file response beyond the normal presign query.

### Decision: Do not add a file-scoped retrieval API

Search stays workspace-wide under the existing RBAC filter. Chat and the agent both already query `files_chunks`. This change fixes the path that stores those chunks and the path that signs the preview. The client still must not send `workspace_id` or `file_id`.

### Decision: Prove search with the existing indexers

A test that extracts a small text PDF, runs the file index task, and searches with `WorkspaceVectorSearch` must be able to return that file's chunk for a matching query. If a current branch skips enqueue, drops the `workspace_id`, or never writes `ready`, fix that branch. Do not add a parallel writer.

## Risks / Trade-offs

- [SigV4 breaks an older MinIO that only accepts SigV2] → Local and current MinIO accept SigV4. Cover both backends in the client test.
- [The live PDFs were uploaded before chunks landed] → Do not backfill. After the fix, a new upload of the same text PDF is the acceptance path.
- [Empty retrieval can still happen when the question does not match the text] → The requirement is matching extracted text, not every question.

## Migration Plan

Ship with the existing `workflow_dispatch` deploy. No new migration. No new env keys. After the API is live, re-upload a text PDF and ask Chat and the agent about its text. The frontend status change ships separately.

## Open Questions

None. Image-only PDFs stay `no_text`.
