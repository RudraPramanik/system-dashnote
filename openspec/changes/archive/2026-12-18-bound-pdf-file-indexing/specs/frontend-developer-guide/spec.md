## MODIFIED Requirements

### Requirement: Missing indexing_status is not perpetual indexing
The guide MUST document `indexing_status` and `indexing_error` on file JSON. For a file whose `indexing_status` is `pending`, `extracting`, or `embedding`, the guide MUST tell the client to keep a short indexing state and to refetch until `ready` or `failed`. On `failed`, the guide MUST tell the client to stop indexing UI and to show `indexing_error` in user-readable form. On `ready`, the guide MUST tell the client to stop indexing UI. The guide MUST NOT instruct a permanent “Indexing…” badge. When `extracted_text` or `summary` is present, the guide MUST still treat that as output the UI can show, including when status is `ready` and tags are still empty. For notes, and for file JSON whose `indexing_status` is null, the guide MUST keep the short lag copy and MUST NOT tell the client to invent a forever “Indexing…” state because a note field is absent.

#### Scenario: File card without indexing_status
- **GIVEN** file JSON has `indexing_status` null
- **WHEN** the guide describes that file card
- **THEN** the guide MUST NOT require a forever “Indexing…” badge
- **AND** MUST allow a brief lag message, then idle or “ready” copy
- **AND** MUST recommend showing `summary` or an extracted preview when those fields are present

#### Scenario: File card follows indexing_status
- **GIVEN** OpenAPI lists `indexing_status` on files
- **WHEN** a file's status is `pending`, `extracting`, or `embedding`
- **THEN** the guide MUST tell the client to show indexing and to refetch until `ready` or `failed`
- **AND** on `failed` the guide MUST tell the client to stop and surface `indexing_error`
- **AND** on `ready` the guide MUST tell the client to stop even if `tags` are still empty

#### Scenario: Notes stay on lag copy
- **GIVEN** note JSON has no `indexing_status`
- **WHEN** the guide describes a note after create or update
- **THEN** the guide MUST keep a short lag copy
- **AND** MUST NOT reuse the file status enum as if notes already expose it

#### Scenario: RAG after file indexing lag
- **WHEN** a user asks Chat about an uploaded file after `indexing_status` is `ready`
- **THEN** the guide MUST state that Fast RAG and the agent search indexed files as well as notes
- **AND** MUST NOT tell the client to send `workspace_id` or `file_id` on `/ai/*` bodies
