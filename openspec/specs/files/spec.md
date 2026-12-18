## Purpose

Exposes file automation output (extracted text, summary, tags) and indexing state (`indexing_status`, `indexing_error`) on the files API, and keeps background metadata generation from failing permanently on salvageable structured-LLM JSON so clients can see ingest progress and a terminal ready or failed outcome.

## Requirements

### Requirement: File JSON includes automation fields
`FileResponse` MUST include `summary` (nullable string), `tags` (JSON list of strings, default empty), and `extracted_text` (nullable string). `GET /files/{file_id}` MUST populate `extracted_text` from the stored extraction when present, truncated to a documented maximum so a single file cannot blow the payload. List endpoints MAY set `extracted_text` to null while still returning `summary` and `tags`. No Alembic migration is required when these columns already exist on `files`.

#### Scenario: Detail after successful extraction
- **GIVEN** the worker has saved non-empty `extracted_text` for a file the caller can read
- **WHEN** the client calls `GET /files/{file_id}`
- **THEN** the JSON MUST include that text (truncated if longer than the cap)
- **AND** MUST include `summary` and `tags` as stored (null or empty if metadata has not succeeded)

#### Scenario: List stays compact
- **GIVEN** at least one file with long extracted text
- **WHEN** the client calls `GET /files/`
- **THEN** each item MUST still include `summary` and `tags`
- **AND** `extracted_text` MUST be null or omitted so list payloads stay small

### Requirement: File metadata parse survives salvageable JSON
When the automation worker generates file summary and tags, it MUST parse structured LLM output with JSON salvage. Salvageable malformations (markdown fences, preamble, extra opening braces wrapping a valid object) MUST NOT leave the job failed if a valid summary and tags object can be recovered. Unrecoverable output MAY fail the job for retry according to existing worker policy. Vector indexing of the file MUST NOT depend on metadata success.

#### Scenario: Extra brace around valid metadata object
- **GIVEN** extracted text exists and the LLM returns JSON with a recoverable extra `{` before a valid `summary`/`tags` object
- **WHEN** `generate_file_metadata` runs
- **THEN** `files.summary` and `files.tags` MUST be persisted
- **AND** file vectors already written MUST remain

#### Scenario: Metadata failure does not un-index the file
- **GIVEN** file chunks were already upserted to the files collection
- **WHEN** metadata generation fails with unrecoverable JSON
- **THEN** those vectors MUST remain available for retrieval
- **AND** `summary`/`tags` MAY stay empty until a later successful job

### Requirement: File JSON includes indexing state
`FileResponse` on `GET /files/{file_id}` and `GET /files/` MUST include `indexing_status` and `indexing_error`. `indexing_status` MUST be one of `pending`, `extracting`, `embedding`, `ready`, `failed`, or null. Null MUST mean the row predates this field and MUST NOT be treated as in-progress work. New uploads MUST persist a non-null status. `indexing_error` MUST be null unless `indexing_status` is `failed`, and then MUST be a short reason code rather than a stack trace. Allowed reason codes are `no_text`, `parse_failed`, `parse_timeout`, `embed_failed`, `embed_timeout`, `ai_unavailable`, and `vector_store_unavailable`. `extracted_text` on list responses MUST stay null or omitted. Read access to these fields MUST follow existing file RBAC for that `workspace_id`: owner and admin read any file in the workspace; a member reads non-private files and files they created.

#### Scenario: Detail shows a terminal failure
- **GIVEN** a file the caller can read whose indexing ended `failed` with reason `no_text`
- **WHEN** the client calls `GET /files/{file_id}`
- **THEN** `indexing_status` MUST be `failed`
- **AND** `indexing_error` MUST be `no_text`
- **AND** `summary`, `tags`, and `extracted_text` MUST still be present under their existing rules

#### Scenario: List exposes status without extracted text
- **GIVEN** a file with `indexing_status` `embedding` and a long `extracted_text`
- **WHEN** the client calls `GET /files/`
- **THEN** the item MUST include `indexing_status` `embedding`
- **AND** `extracted_text` MUST be null or omitted

#### Scenario: Legacy row stays null
- **GIVEN** a file row created before `indexing_status` existed
- **WHEN** the client reads that file
- **THEN** `indexing_status` MUST be null
- **AND** `indexing_error` MUST be null

#### Scenario: Member cannot read another member's private file status
- **GIVEN** member A created a private file with `indexing_status` `ready`
- **WHEN** member B in the same workspace calls `GET /files/{file_id}` for that file
- **THEN** the API MUST deny the read
- **AND** MUST NOT return that file's `indexing_status`

### Requirement: New file indexing reaches a terminal status
For a file uploaded after this field exists, `indexing_status` MUST be `pending` only while work is queued, `extracting` while text is being read, and `embedding` while vectors are being written. When the worker finishes, the status MUST be `ready` or `failed`. A finished worker attempt MUST NOT leave `pending`, `extracting`, or `embedding`. Status writes MUST filter by the file's `workspace_id`. Metadata summary and tags MAY lag `ready` and MUST NOT be required to flip the status.

#### Scenario: Successful text file ends ready
- **GIVEN** a newly uploaded text PDF the worker can embed
- **WHEN** vector upsert for that file succeeds
- **THEN** `indexing_status` MUST be `ready`
- **AND** `indexing_error` MUST be null

#### Scenario: Worker give-up is visible
- **GIVEN** a newly uploaded PDF whose extraction or embedding does not succeed
- **WHEN** the worker stops trying
- **THEN** `indexing_status` MUST be `failed`
- **AND** `indexing_error` MUST be one of the allowed reason codes
