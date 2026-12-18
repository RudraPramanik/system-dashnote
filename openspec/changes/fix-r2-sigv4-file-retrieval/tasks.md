## 1. SigV4 presign

- [x] 1.1 Set `signature_version` `s3v4` on the shared S3-compatible client. For R2, set region `auto`.
- [x] 1.2 Keep `presigned_url` as a `get_object` GET. Keep worker download on `get_storage().download`. Leave local storage without a presigned URL.
- [x] 1.3 Add a test that an R2 presigned URL uses SigV4 (`X-Amz-Algorithm=AWS4-HMAC-SHA256`) and is not a SigV2 query.

## 2. Text PDF retrieval

- [x] 2.1 Add a test where a small text PDF reaches `ready` and `WorkspaceVectorSearch` can return that file's chunk for a query that matches the extracted text, under the file's `workspace_id`.
- [x] 2.2 If that test fails because enqueue, payload `workspace_id`, or the `ready` write is wrong, fix that path inside `FileVectorIndexer` and the existing file worker. Do not add a second writer.
- [x] 2.3 Confirm Chat and agent search still both call that wrapper. Do not add `file_id` or `workspace_id` to the `/ai/*` request body. Leave scanned PDFs as `failed` / `no_text`.

## 3. Checks

- [x] 3.1 Run the storage and file-index tests. Do not change the embedding dimension or add OCR.
- [x] 3.2 Leave the Next.js status mapping to `use-file-indexing-status`.
