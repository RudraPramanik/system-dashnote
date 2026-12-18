## Why

The production file page for `oldmansea.pdf` renders `Unauthorized SigV2 authorization is not supported. Please use SigV4 instead.` The browser preview uses `get_storage().presigned_url()`, and the R2 client is created without SigV4. The same upload is not a source in Chat: the question about that PDF returns the empty-retrieval sentence and cites notes. Chat (`/ai/chat*`) and the agent (`/ai/agent*`) already search `files_chunks`, so a text PDF that never becomes `ready`, or whose chunks are not returned, cannot be used.

## What Changes

- R2 (and the shared S3-compatible client) presigned GET URLs MUST be Signature Version 4. The PDF iframe MUST be able to load the object. Local `STORAGE_BACKEND=local` stays a path with no presign.
- A text PDF the worker can extract MUST reach `ready` with chunks in the files collection for that `workspace_id`, and Chat and the agent MUST be able to return one of those chunks. Scanned PDFs stay `failed` / `no_text` (no OCR). The client MUST NOT send `workspace_id` or `file_id` on `/ai/*`.
- Assumption: the Next.js badge that hides `ready` is `use-file-indexing-status` in the DashNotes repo. This change does not edit that app.

## Capabilities

### New Capabilities

<!-- None. -->

### Modified Capabilities

- `production-platform`: Remote object presigned URLs use SigV4 so browsers can fetch the file.
- `file-indexing`: A text PDF that finishes indexing is actually returned by existing Chat and agent search.

## Impact

- `src/core/storage/client.py` client config (`signature_version` s3v4; R2 region `auto`). No new routes, no embedding-dimension change, no second retrieval stack.
- Worker and search stay on `FileVectorIndexer` and `WorkspaceVectorSearch`.
