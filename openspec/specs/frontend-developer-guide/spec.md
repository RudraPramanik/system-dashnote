## Purpose

Detailed frontend developer / AI-agent guide for building a Next.js client against the DashNoteSystem API.

## Requirements

### Requirement: Frontend guide exists as the single entry point
The repository SHALL provide a detailed frontend developer guide at `docs/documentation/frontendguide.md` that a human or AI agent can use to build a Next.js client against the DashNoteSystem API without reading every backend blueprint first.

#### Scenario: Guide file is present and non-empty
- **WHEN** a reader opens `docs/documentation/frontendguide.md`
- **THEN** the file MUST contain a table of contents and substantive sections covering product overview, auth, domain APIs, AI streaming, errors/CORS, and a B-gate checklist

#### Scenario: Guide points to canonical backend docs
- **WHEN** a reader needs deeper backend architecture or AI laws
- **THEN** the guide MUST link to at least `system.md`, `auth.md`, and `ai.md` (under `docs/documentation/`) rather than re-copying those documents in full

### Requirement: Auth and tenancy contract for clients
The guide SHALL document how the frontend authenticates and how workspace tenancy is established so clients do not invent alternate tenant scoping.

#### Scenario: Token lifecycle documented
- **WHEN** a frontend implements login
- **THEN** the guide MUST describe `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, and `POST /auth/logout`, including that protected calls use `Authorization: Bearer <access_token>`

#### Scenario: Workspace comes from JWT only
- **WHEN** a frontend sends API requests for notes, files, or AI
- **THEN** the guide MUST state that `workspace_id` and `role` come from the JWT (`wid`, `role`) via server `RequestContext`, and clients MUST NOT pass a client-chosen workspace id to override tenancy on those routes

#### Scenario: RBAC UX implications
- **WHEN** a frontend renders notes or files for role `member` vs `owner`/`admin`
- **THEN** the guide MUST summarize notes/files visibility and mutation rules so the UI can hide or disable forbidden actions

### Requirement: Domain API map for the product UI
The guide SHALL map product UI areas to HTTP prefixes so implementers know which routers to call for each screen.

#### Scenario: Core product surfaces listed
- **WHEN** a frontend builds notes, notebooks, files, or workspace/member screens
- **THEN** the guide MUST list the relevant prefixes (`/notes`, `/notebooks`, `/files`, `/workspaces`, `/workspaces/members`) with primary operations (list/create/update/delete/upload as applicable)

#### Scenario: OpenAPI is source of truth for schemas
- **WHEN** exact request or response fields are needed
- **THEN** the guide MUST instruct readers to verify schemas against the running API OpenAPI docs (`/docs`) and MUST NOT claim frozen field lists as more authoritative than OpenAPI

### Requirement: AI chat, agent, and threads client contracts
The guide SHALL document AI surfaces as coexisting features with explicit streaming and citation rules.

#### Scenario: Chat and agent coexist
- **WHEN** a frontend designs AI UI
- **THEN** the guide MUST present `/ai/chat` and `/ai/chat/stream` (fast RAG) and `/ai/agent` and `/ai/agent/stream` (tool loop) as separate modes that MUST both remain available

#### Scenario: SSE citations from metadata only
- **WHEN** a frontend consumes a streaming AI response
- **THEN** the guide MUST require rendering answer tokens from `type: token` events and citations (or equivalent source metadata) only from the final `type: metadata` event — never by parsing citations out of the token text stream

#### Scenario: Threads for conversation continuity
- **WHEN** a frontend implements chat history
- **THEN** the guide MUST document thread list/messages endpoints under `/ai` and how optional `thread_id` continues a conversation

#### Scenario: Agent tool events for UI
- **WHEN** a frontend implements the agent view
- **THEN** the guide MUST describe how to surface tool progress (e.g. tool start/end style events) for a multi-step demo without treating the agent as a replacement for RAG chat
- **AND** MUST describe `approval_required` plus in-thread Approve/Reject for `create_note` / `update_note` so the demo path "agent creates/updates note" can complete

### Requirement: Agent client handles approval_required then resume or reject
The frontend guide MUST document that `POST /ai/agent/stream` may emit `type: "approval_required"` with `tool`, `args`, `thread_id`, and `interrupt_id`, then close the stream. The agent UI MUST then show Approve and Reject. Approve maps to `POST /ai/agent/resume`; reject maps to `POST /ai/agent/reject`. Bodies MUST be limited to `thread_id` and optional `interrupt_id` per OpenAPI. The client MUST NOT send `workspace_id` to override JWT tenancy. The client MUST NOT auto-approve mutations. Chat (`/ai/chat*`) MUST remain a separate mode without this gate.

#### Scenario: Guide describes the approval event
- **WHEN** a frontend implements the agent view
- **THEN** the guide MUST list `approval_required` alongside `token`, `tool_start`, `tool_end`, `done`, and `error`
- **AND** MUST document ending the stream after `approval_required` and reconnecting via resume or reject

#### Scenario: Guide forbids tenant override on resume
- **WHEN** the client calls `/ai/agent/resume` or `/ai/agent/reject`
- **THEN** the guide MUST state that workspace comes from the JWT only
- **AND** MUST forbid a client-chosen `workspace_id` on those bodies

### Requirement: Quiet or empty agent streams fail visibly
The frontend guide MUST require that if an agent (or chat) stream closes with no `token` content, no `done`, no `approval_required`, and no `error` frame, the UI MUST show a user-visible failure (calm copy consistent with LLM unavailability) instead of an empty assistant bubble. A hung wait with no Cancel path MUST NOT be documented as success.

#### Scenario: Empty stream is an error
- **WHEN** `POST /ai/agent/stream` returns HTTP 200 then the body ends without a parsed `token`, `done`, `approval_required`, or `error` event
- **THEN** the documented UI MUST show a visible error
- **AND** MUST NOT leave the user with only a blank reply

### Requirement: Operational UX — async work, errors, and CORS
The guide SHALL document client-visible operational behavior required for a production-quality Next.js integration.

#### Scenario: Indexing lag after create/upload
- **WHEN** a user creates a note or uploads a file
- **THEN** the guide MUST explain that search/RAG may lag until background embedding/automation finishes and SHOULD recommend an “indexing” or delayed-search UX

#### Scenario: Rate limit and LLM failure UX
- **WHEN** the API returns `429` or AI/`503` failures
- **THEN** the guide MUST require user-visible handling (including `Retry-After` for rate limits where present)

#### Scenario: CORS and base URL setup
- **WHEN** a Next.js app calls a local or production API from the browser
- **THEN** the guide MUST document setting the API base URL and ensuring the frontend origin is listed in backend `CORS_ORIGINS` for non-wildcard production configs

### Requirement: B-gate and demo checklist
The guide SHALL include an implementation checklist aligned with goal.md frontend gate B1–B7 and the stranger-test demo path.

#### Scenario: Checklist covers B1–B7
- **WHEN** a team uses the guide to plan frontend work
- **THEN** the guide MUST include checklist items for auth+CORS, notes+upload, chat SSE+citations, threads, agent UI, error states, and TLS-deployed frontend

#### Scenario: Demo path is explicit
- **WHEN** a reader prepares a product demo
- **THEN** the guide MUST list the path: register → create note → upload file → RAG question with citation → agent creates/updates note

### Requirement: Citations may name files as well as notes
The guide SHALL document the OpenAPI `Citation` shape as `note_id`, `chunk_id`, `title`, `relevance_score`, plus `source_type` (`note` | `file`) and `file_id` when the source is a file. Clients MUST render citations only from SSE `type: metadata`. When `source_type` is `file`, the client MUST link to the file detail route using `file_id` and MUST NOT treat `file_id` as a note id.

#### Scenario: File citation navigates to the file
- **WHEN** a chat stream `metadata` payload includes a citation with `source_type` `file` and a `file_id`
- **THEN** the guide MUST instruct the client to show that source and navigate to `/files/{file_id}` (or equivalent)
- **AND** MUST NOT send the user to `/notes/{file_id}`

#### Scenario: Note citation still navigates to the note
- **WHEN** a citation has `source_type` `note` (or omits `source_type` while providing `note_id`)
- **THEN** the client MUST continue to navigate to the note using `note_id`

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

### Requirement: Integrations surfaces for the client
The frontend guide MUST document inbound/integrations routes a Next.js client may call: authenticated WhatsApp link start/confirm/unlink under `/integrations/whatsapp/link*`, and a pointer to inbound email as a provider/n8n webhook (`POST /integrations/inbound/email`) that uses the inbound API key (and optional HMAC), not the user JWT. The guide MUST NOT instruct the browser to send a client-chosen `workspace_id` to override tenancy on those JWT-scoped link routes. Deep provider setup MAY be linked to `docs/inbound-channels.md` instead of copied in full.

#### Scenario: WhatsApp link appears in the domain map
- **WHEN** a frontend adds a “link WhatsApp” setting
- **THEN** the guide MUST list `POST /integrations/whatsapp/link/start`, `POST /integrations/whatsapp/link/confirm`, and `DELETE /integrations/whatsapp/link`
- **AND** MUST state those calls use `Authorization: Bearer <access_token>`

#### Scenario: Inbound email is not a user-session upload
- **WHEN** a frontend author looks for “email ingest”
- **THEN** the guide MUST state inbound email is a signed provider webhook, not a logged-in user multipart upload
- **AND** MUST NOT tell the Next.js app to call it with only the user JWT as the inbound secret

### Requirement: Operational health includes the soft AI probe
The frontend guide MUST document `GET /health` as the hard API/DB/Redis check and `GET /health/ai` as an optional soft Qdrant/LLM probe. UI MAY use `/health/ai` to explain degraded AI; it MUST NOT treat `/health/ai` failure as equivalent to the whole API being down.

#### Scenario: Health table lists both probes
- **WHEN** a frontend implements a status or “AI unavailable” banner
- **THEN** the guide MUST mention `GET /health` and `GET /health/ai`
- **AND** MUST distinguish hard unavailability from soft AI degradation

### Requirement: Diagnostic search uses the mounted GET contract
The frontend guide MUST document engineering/diagnostic search as `GET /ai/test-search` with query parameters `q` and optional `limit`. It MUST NOT present `POST /ai/test-search` as the live product or diagnostic contract. Workspace isolation MUST remain JWT-only (`wid`); clients MUST NOT send `workspace_id` on this route.

#### Scenario: Guide agrees with itself on test-search
- **WHEN** a frontend or agent follows the AI domain map and the quick-reference section
- **THEN** both MUST describe `GET /ai/test-search`
- **AND** MUST NOT leave a contradictory `POST /ai/test-search` as the primary documented method
