## ADDED Requirements

### Requirement: A ready text PDF is returned by chat and the agent
When a PDF with a text layer reaches `indexing_status` `ready`, Chat (`POST /ai/chat` and `POST /ai/chat/stream`) and the agent (`POST /ai/agent` and `POST /ai/agent/stream`) MUST be able to return a chunk from that file for a question that matches the extracted text. Those chunks MUST stay in the files collection and MUST stay filtered by the caller's `workspace_id` and role. A failed preview URL MUST NOT by itself prevent that search. The client MUST NOT send `workspace_id` or `file_id` to select the tenant. A scanned PDF MUST remain `failed` with `no_text` and MUST NOT be searched as if it had text.

#### Scenario: Chat cites the text PDF
- **GIVEN** a text PDF in the caller's workspace is `ready`
- **AND** the caller's role may read that file
- **WHEN** the caller asks Chat a question that matches the extracted text
- **THEN** retrieval MUST be able to include a chunk from that file
- **AND** `POST /ai/agent` MUST still exist as a separate route

#### Scenario: Agent uses the same file
- **GIVEN** the same ready text PDF
- **WHEN** the caller asks the agent a question that matches the extracted text
- **THEN** the agent MUST be able to ground on that file's chunks
- **AND** the request body MUST NOT be required to carry `workspace_id` or `file_id`

#### Scenario: Preview failure is not an empty search
- **GIVEN** the browser presigned URL for the PDF is rejected
- **AND** the file is `ready` with chunks stored
- **WHEN** Chat searches for that text
- **THEN** retrieval MUST still be able to include those chunks
