## Purpose

Turns an uploaded PDF into workspace file vectors, or into a terminal failure, so Chat and the agent can use the file and the worker cannot sit on one document forever.

## ADDED Requirements

### Requirement: PDF extraction finishes or fails
When a caller uploads a PDF, text extraction MUST return extracted text or a terminal failure within a configured page budget and a configured deadline. A parse that does not return MUST NOT leave that file `pending`, and MUST NOT prevent a later small text file in the same worker from reaching `ready`. The upload HTTP response MUST still succeed once the bytes are stored. Extraction MUST stay scoped to the file's `workspace_id`.

#### Scenario: Text PDF extracts inside the budget
- **GIVEN** a PDF with a text layer within the configured page budget
- **WHEN** the worker extracts it
- **THEN** non-empty text MUST be stored on that file
- **AND** the file MUST leave `pending`

#### Scenario: Parse does not return
- **GIVEN** a PDF whose text extraction does not return before the configured deadline
- **WHEN** the deadline passes
- **THEN** that file MUST become `failed` with a parse-timeout reason
- **AND** a later small text file processed by the same worker MUST still be able to reach `ready`

#### Scenario: Upload does not wait for extraction
- **GIVEN** an authenticated upload of a PDF the caller may create
- **WHEN** the API accepts the bytes
- **THEN** the HTTP response MUST complete without waiting for extraction or embedding
- **AND** a dropped background job MUST NOT change the HTTP success of that upload

### Requirement: Empty or scanned PDF fails closed
A PDF whose extraction yields no usable text MUST end as `failed` with a no-text reason. The system MUST NOT enqueue embedding for that file, MUST NOT write file vectors, and MUST NOT call an OCR engine. Image-only and empty PDFs are this case.

#### Scenario: Scanned PDF has no text layer
- **GIVEN** a PDF the extractor reads as empty or whitespace
- **WHEN** extraction finishes
- **THEN** `indexing_status` MUST be `failed`
- **AND** `indexing_error` MUST indicate no text
- **AND** no vectors for that file MUST be written

### Requirement: Text file embedding is bounded and resumable
When extracted text is non-empty and both AI and the vector store are enabled, the worker MUST embed that text under a per-batch wall clock and MUST upsert the resulting vectors into the files collection for that file's `workspace_id`. A batch that exceeds the wall clock MUST be aborted. Chunks from a batch that already succeeded MUST be reused on a retry and MUST NOT be sent to the embedding provider again. The file MUST become `ready` only after those vectors are written. Summary and tags MAY still be empty at `ready`. Vector visibility MUST follow the file's privacy and `created_by`, using the same role rules as note search: owner and admin see all workspace file chunks; a member sees public chunks and their own private chunks.

#### Scenario: Text PDF becomes ready
- **GIVEN** non-empty extracted text for a file in workspace W
- **AND** AI and the vector store are enabled
- **WHEN** embedding finishes inside the batch wall clock
- **THEN** `indexing_status` MUST be `ready`
- **AND** `indexing_error` MUST be null
- **AND** chunks MUST be stored in the files collection with `workspace_id` W

#### Scenario: A stalled embedding batch is aborted
- **GIVEN** a batch of uncached chunks whose provider call does not return within the wall clock
- **WHEN** the wall clock expires
- **THEN** that call MUST be aborted
- **AND** the file MUST NOT stay `pending` or `embedding` after the worker gives up
- **AND** the file MUST be `failed` with an embed-timeout reason if no later attempt writes the vectors

#### Scenario: Retry skips chunks already embedded
- **GIVEN** an earlier attempt cached vectors for some chunks of the file and then stopped
- **WHEN** embedding runs again for the same text
- **THEN** those cached chunks MUST NOT be sent to the embedding provider again
- **AND** the attempt MUST still be able to upsert a complete set and reach `ready`

#### Scenario: Member cannot retrieve another member's private file
- **GIVEN** member A owns a private file that reached `ready` in the workspace
- **WHEN** member B in the same workspace searches through Chat or the agent
- **THEN** that file's chunks MUST NOT be returned
- **AND** an owner or admin in the workspace MAY receive them

### Requirement: Soft AI dependencies end the file instead of hanging
If AI is disabled or the vector store cannot accept the upsert, file indexing MUST set `failed` with a short reason and MUST NOT leave the file `pending` or `embedding`. This MUST NOT fail an upload that already returned, MUST NOT mark `GET /health` unhealthy, and MUST NOT block API or worker startup. Chat (`/ai/chat` and `/ai/chat/stream`) and the agent (`/ai/agent` and `/ai/agent/stream`) MUST both remain.

#### Scenario: Vector store unavailable
- **GIVEN** extracted text is non-empty
- **AND** the vector store cannot accept writes
- **WHEN** indexing runs
- **THEN** the file MUST be `failed` with a vector-store reason
- **AND** `GET /health` MUST still reflect only Postgres and Redis

#### Scenario: AI disabled
- **GIVEN** AI is disabled
- **WHEN** a PDF upload is processed
- **THEN** the file MUST NOT remain `pending`
- **AND** the API process MUST stay up

### Requirement: A ready file is visible to existing retrieval
Once a file is `ready`, Fast RAG and the workspace agent MUST be able to ground an answer on that file through the existing workspace search. This capability MUST NOT add a retrieval route and MUST NOT replace Chat with the agent. The client MUST NOT send `workspace_id` on `/ai/*` to choose the tenant.

#### Scenario: Chat can use a ready file
- **GIVEN** a file in the caller's workspace is `ready`
- **AND** the caller's JWT workspace matches that file
- **WHEN** the caller asks a question that matches the file via `POST /ai/chat` or `POST /ai/chat/stream`
- **THEN** retrieval MUST be able to include a chunk from that file
- **AND** `POST /ai/agent` MUST still exist as a separate route

#### Scenario: Agent can use the same ready file
- **GIVEN** a file in the caller's workspace is `ready`
- **WHEN** the caller asks the agent about that document via `POST /ai/agent` or `POST /ai/agent/stream`
- **THEN** the agent MUST be able to ground the answer on that file's chunks
- **AND** the request body MUST NOT be required to carry `workspace_id` or `file_id` to select the tenant
