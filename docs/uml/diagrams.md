# DashNoteSystem UML Diagrams

Source: [`docs/documentation/lld.md`](../documentation/lld.md) · system map: [`docs/documentation/system.md`](../documentation/system.md)

---

## 1. Protected HTTP request

Sequence for any JWT-protected route (notes, files, AI chat, etc.).

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant N as Nginx
    participant P as ProxyHeadersMiddleware
    participant RL as RateLimiter
    participant R as Redis
    participant O as oauth2_scheme
    participant D as get_current_context
    participant TS as TokenStore
    participant RT as Router
    participant PM as Permissions
    participant RP as Repository
    participant DB as PostgreSQL

    C->>N: HTTP + Authorization Bearer
    N->>P: Forward X-Forwarded-For, X-Request-ID
    P->>RL: enforce_global_rate_limit
    RL->>R: INCR rate_limit key
    alt limit exceeded
        RL-->>C: 429 Retry-After
    end
    RL->>O: extract token
    O->>D: decode JWT
    D->>TS: optional blacklist check jti
    D-->>RT: RequestContext sub wid role
    RT->>PM: require_roles / domain helper
    alt forbidden
        PM-->>C: 403
    end
    RT->>RP: query workspace_id scoped
    RP->>DB: tenant_filter + SQL
    DB-->>RP: rows
    RP-->>RT: models
    RT-->>C: Pydantic JSON response
```

---

## 2. Application layers

Component view of the backend layering (§6).

```mermaid
flowchart TB
    subgraph Edge["Edge"]
        NGINX[Nginx limit_req proxy]
    end

    subgraph App["App shell — main.py"]
        MW[Middleware CORS ProxyHeaders]
        RL[Global rate limit]
        RT[Routers auth notes files ai]
        MET[GET /metrics]
    end

    subgraph Security["core/security"]
        CTX[RequestContext JWT decode]
        RBAC[require_roles permissions]
    end

    subgraph Domain["Domain modules"]
        AUTH[auth]
        NOTES[notes notebooks]
        FILES[files]
        WS[workspaces membership]
    end

    subgraph AI["AI stack"]
        ROUTES[ai_routes ai_gateway]
        CORE[ai embeddings retrieval rag]
        SLLM[shared/llm retry structured]
        MEM[ai_memory ai/memory]
        AGENT[workflows tools checkpointer]
        WRK[worker ARQ automation]
    end

    subgraph Infra["Infrastructure"]
        PG[(PostgreSQL)]
        RD[(Redis)]
        QD[(Qdrant)]
        ST[StorageBackend local S3]
        OBS[observability Langfuse]
    end

    NGINX --> MW
    MW --> RL --> RT
    RT --> CTX --> RBAC
    RT --> Domain
    RT --> ROUTES
    ROUTES --> CORE
    ROUTES --> SLLM
    CORE --> MEM
    ROUTES --> AGENT
    AGENT --> SLLM
    WRK --> SLLM
    Domain --> PG
    Domain --> RD
    Domain --> ST
    CORE --> QD
    CORE --> RD
    WRK --> CORE
    WRK --> QD
    RT --> MET
    CORE --> OBS
```

---

## 3. Embedding pipeline (Slice 1)

Note content → chunks → cached embeddings.

```mermaid
sequenceDiagram
    autonumber
    participant API as notes/router
    participant ARQ as ARQ Redis queue
    participant W as embed_note_task
    participant P as EmbeddingPipeline
    participant CH as TextChunker
    participant CA as EmbeddingCache
    participant RD as Redis
    participant EP as LiteLLM Provider
    participant LF as LiteLLM API

    API->>ARQ: enqueue IndexingRequest
    ARQ->>W: dequeue job
    W->>P: process_note
    P->>CH: chunk_note title + content
    CH-->>P: list ChunkResult

    loop each chunk
        P->>CA: get_cached_vector text
        CA->>RD: GET embed:v1 sha256
        alt cache hit
            RD-->>P: vector
        else cache miss
            P->>EP: embed_texts batch
            EP->>LF: aembedding
            LF-->>EP: vectors
            EP-->>P: EmbeddingVector
            P->>CA: cache_vector
            CA->>RD: SETEX
        end
    end

    P-->>W: EmbeddedChunk list + metrics
```

---

## 4. ARQ worker indexing

Full worker path including Qdrant upsert (Slice 1 + 2).

```mermaid
sequenceDiagram
    autonumber
    participant W as embed_note_task
    participant P as EmbeddingPipeline
    participant I as NoteVectorIndexer
    participant Q as WorkspaceVectorIndex
    participant QD as Qdrant

    W->>W: validate IndexingRequest
    alt DELETE operation
        W->>I: delete_note
        I->>Q: delete by note_id
        Q->>QD: delete points
    else UPSERT
        W->>P: process_note
        P-->>W: EmbeddedChunk list
        W->>I: index_note_chunks
        I->>I: delete_note then upsert
        I->>Q: upsert points + payload
        Q->>QD: upsert workspace_id visibility created_by
    end
    W-->>W: IndexingResult log metrics
```

---

## 5. Semantic search + RBAC

`GET /ai/test-search` and internal retrieval used by RAG. Dual collections: `notes_chunks` + `files_chunks`, merged by score under one RBAC/`workspace_id` filter.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RT as ai_gateway/search
    participant CTX as RequestContext
    participant WS as WorkspaceVectorSearch
    participant EP as EmbeddingProvider
    participant F as build_rbac_filter
    participant QD as Qdrant

    C->>RT: GET /ai/test-search q limit
    RT->>CTX: get_current_context JWT
    Note over RT,CTX: workspace_id never from query params
    RT->>WS: search q workspace_id user_id role
    WS->>EP: embed_single q
    EP-->>WS: query vector
    WS->>F: build_rbac_filter
    F-->>WS: Filter must workspace_id should visibility
    par notes_chunks
        WS->>QD: query_points notes_chunks filter rbac
        QD-->>WS: note payloads
    and files_chunks
        WS->>QD: query_points files_chunks filter rbac
        QD-->>WS: file payloads
    end
    WS->>WS: merge by score truncate limit
    WS-->>RT: SearchResult list note and file
    RT-->>C: JSON hits chunk_id score visibility source_type
```

---

## 6. RAG chat (JSON)

`POST /ai/chat` with optional thread memory.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RT as ai_routes/chat
    participant CTX as RequestContext
    participant RS as RagService
    participant TS as ThreadService
    participant CB as ContextBuilder
    participant WS as WorkspaceVectorSearch
    participant LLM as acompletion_with_fallback
    participant TR as ThreadRepository
    participant DB as PostgreSQL

    C->>RT: POST /ai/chat message thread_id
    RT->>CTX: JWT
    RT->>RT: harness control plane bind + AI budget gate
    Note over RT: deny → 429 budget_exceeded or 503 provider down
    RT->>RS: answer question thread_id db

    opt thread_id set
        RS->>TS: get_or_create_thread load history
        TS->>TR: workspace scoped queries
        TR->>DB: ai_threads ai_messages
    end

    RS->>WS: search RBAC dual collections
    WS-->>RS: retrieved note and file chunks
    RS->>CB: build history + chunks budget
    CB-->>RS: messages array
    RS->>LLM: acompletion_with_fallback response_format RAGAnswer
    LLM-->>RS: answer cited_chunk_ids
    RS->>RS: ground citations to retrieved set

    opt db session
        RS->>TS: persist_turn
        TS->>TR: insert messages
        TS->>TS: set_title_for_new_thread one-shot
    end

    RS-->>RT: ChatResult thread_id citations title
    RT-->>C: ChatResponse JSON
```

---

## 7. RAG streaming (SSE)

`POST /ai/chat/stream` — same logic, progressive tokens.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RT as ai_routes/chat
    participant RS as RagService
    participant LLM as acompletion_with_fallback stream

    C->>RT: POST /ai/chat/stream
    RT->>RT: harness control plane before generate
    RT->>RS: stream_answer frozen strings

    RS->>RS: retrieve dual collections + ContextBuilder same as answer

    loop token stream
        RS->>LLM: acompletion_with_fallback stream True
        LLM-->>RS: delta
        RS-->>RT: StreamToken
        RT-->>C: SSE type token
    end

    RS-->>RT: StreamMetadata citations thread_id
    RT-->>C: SSE type metadata
    RT-->>C: data DONE

    Note over RT,C: Headers Cache-Control no-cache X-Accel-Buffering no
```

---

## 8. Conversation memory layers

Class collaboration — product layer vs agent execution layer.

```mermaid
classDiagram
    direction TB

    class RequestContext {
        +user_id str
        +workspace_id str
        +role str
    }

    class AIThread {
        +id UUID
        +workspace_id str
        +created_by str
        +title str nullable
        +is_active bool
    }

    class AIMessage {
        +id UUID
        +thread_id UUID
        +role str
        +content str
        +citations JSONB
    }

    class ThreadRepository {
        +list_threads(db, workspace_id, user_id)
        +get_recent_messages(...)
        +delete_thread(...) soft
    }

    class ThreadService {
        +get_or_create_thread(...)
        +load_history(...)
        +persist_turn(...)
        +set_title_for_new_thread(...)
    }

    class ContextBuilder {
        +build(question, history, chunks) BuiltContext
    }

    class RagService {
        +answer(...) ChatResult
        +stream_answer() StreamEvent
    }

    class AsyncPostgresSaver {
        <<LangGraph execution layer>>
        +checkpoints by thread_id string
    }

    AIThread "1" --> "*" AIMessage
    ThreadRepository --> AIThread
    ThreadRepository --> AIMessage
    ThreadService --> ThreadRepository
    RagService --> ThreadService
    RagService --> ContextBuilder
    RagService ..> RequestContext : plain strings only at boundary

    note for AsyncPostgresSaver "Linked to AIThread.id by thread_id string no FK"
    note for AIThread "title set one-shot after first turn null-only no backfill"
```

---

## 9. LangGraph agent loop

State machine + invoke sequence for `POST /ai/agent*` (separate from `/ai/chat*`). Mutation tools HITL-interrupt; resume/reject continue the checkpointed turn.

```mermaid
stateDiagram-v2
    [*] --> Agent: START
    Agent --> Tools: tool_calls present AND steps_taken less max
    Tools --> Agent: tool results read-only
    Tools --> Interrupted: create_note or update_note interrupt
    Interrupted --> Agent: POST /ai/agent/resume
    Interrupted --> [*]: POST /ai/agent/reject
    Agent --> [*]: no tools OR max iterations
```

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RT as ai_routes/agent
    participant G as workspace_assistant graph
    participant M as call_model acompletion_with_fallback
    participant TN as tool_node
    participant T as StructuredTools
    participant RS as RagService
    participant NS as NoteService
    participant CP as AsyncPostgresSaver

    C->>RT: POST /ai/agent or /ai/agent/stream
    RT->>RT: harness control plane bind + budget gate
    RT->>RT: db_session_var.set
    RT->>G: ainvoke or astream state config thread_id
    G->>CP: load checkpoint optional

    loop until END or AGENT_MAX_ITERATIONS or interrupt
        G->>M: acompletion_with_fallback tools function defs
        alt tool_calls
            M-->>G: assistant message + tools
            G->>TN: execute_tools
            Note over TN: tenant from HarnessContext only
            alt search_notes summarize_workspace
                TN->>RS: answer workspace_id user_id role
                TN-->>G: tool messages
            else create_note update_note
                TN->>TN: interrupt pending approval
                G->>CP: save checkpoint
                RT-->>C: approval_required tool args thread_id interrupt_id
                Note over C,RT: stream may close; chat path stays separate
                alt Approve
                    C->>RT: POST /ai/agent/resume thread_id interrupt_id
                    RT->>G: resume checkpoint
                    TN->>NS: NoteService db from contextvar
                    TN-->>G: tool messages
                else Reject
                    C->>RT: POST /ai/agent/reject thread_id interrupt_id
                    RT-->>C: turn ended without mutation
                end
            end
        else final answer
            M-->>G: text response
        end
    end

    G->>CP: save checkpoint
    RT->>RT: db_session_var.reset
    alt LLM candidates exhausted
        RT-->>C: 503 LLM temporarily unavailable
    else success
        RT-->>C: AgentResponse or done SSE steps_taken tool_calls_made title
    end
```

---

## 10. Docker Compose deployment

Runtime deployment view (see also [`docs/documentation/system.md`](../documentation/system.md)). Grafana is optional (Cloud or a separately added service) — **not** a default Compose service.

```mermaid
flowchart LR
    subgraph Host["Host"]
        U[Client browser curl]
    end

    subgraph Compose["docker compose"]
        NG[nginx :80]
        API[api :8000]
        WRK[worker ARQ]
        PG[(db postgres :5432)]
        RD[(redis :6379)]
        QD[(qdrant :6333)]
        PR[prometheus :9090]
        MG[migrate one-shot]
    end

    U -->|HTTP 80| NG
    U -.->|debug 8000| API
    NG --> API
    API --> PG
    API --> RD
    API --> QD
    WRK --> PG
    WRK --> RD
    WRK --> QD
    PR -->|scrape /metrics| API
    MG --> PG

    note1[notes router enqueues embed jobs to Redis]
    API -.-> note1
    note1 -.-> WRK
```

---

## 11. Automation fan-out (Slice 7)

File upload and note create event pipelines through the ARQ worker.

```mermaid
sequenceDiagram
    autonumber
    participant API as files/notes router
    participant BUS as emit_event
    participant ARQ as ARQ Redis
    participant W as worker
    participant ST as StorageBackend
    participant FPE as FileParsingEngine
    participant DB as PostgreSQL
    participant LLM as acompletion_structured
    participant EP as EmbeddingPipeline
    participant QD as Qdrant

    alt FileUploadedEvent
        API->>BUS: FileUploadedEvent
        BUS->>ARQ: handle_file_uploaded
        ARQ->>W: dequeue
        W->>ST: download storage_key
        W->>FPE: extract_text mime
        FPE-->>W: extracted_text
        W->>DB: UPDATE files.extracted_text
        W->>ARQ: enqueue index_file_chunks
        W->>ARQ: enqueue generate_file_metadata
        ARQ->>W: index_file_chunks
        W->>EP: process_note file content
        W->>QD: FileVectorIndexer upsert files_chunks
        ARQ->>W: generate_file_metadata
        W->>LLM: FileMetadataAnalysis schema
        LLM-->>W: summary + tags
        W->>DB: UPDATE files.summary tags
    else NoteCreatedEvent
        API->>BUS: NoteCreatedEvent
        BUS->>ARQ: handle_note_created
        ARQ->>W: dequeue
        W->>ARQ: enqueue generate_note_tags
        ARQ->>W: generate_note_tags
        W->>LLM: NoteTagAnalysis schema
        LLM-->>W: tags
        W->>DB: UPDATE notes.tags
    end

    Note over W,LLM: Transient LLM failure re-raises for ARQ retry
```

---

## 12. Shared LLM layer (Slice 7.5)

Class collaboration for structured completions and wall-clock + candidate fallback (RAG, agent, titles).

```mermaid
classDiagram
    direction TB

    class acompletion_structured {
        +messages list
        +schema BaseModel
        +max_tokens int
        +returns BaseModel
    }

    class acompletion_with_fallback {
        +kwargs litellm params
        +wall_clock timeout
        +LLM_MODEL plus LLM_MODEL_FALLBACKS
        +returns ModelResponse
    }

    class acompletion_with_retry {
        +kwargs litellm params
        +transient retries
        +returns ModelResponse
    }

    class parse_structured_response {
        +raw str
        +schema type
        +returns BaseModel
    }

    class extract_json_blob {
        +raw str
        +returns str JSON
    }

    class StructuredLLMParseError {
        <<ValueError>>
    }

    class RETRYABLE_EXCEPTIONS {
        RateLimitError
        Timeout
        ServiceUnavailableError
        APIConnectionError
    }

    class generate_note_tags {
        worker task
    }

    class generate_file_metadata {
        worker task
    }

    class AutomationDecisionEngine {
        evaluate_action
    }

    class call_model {
        workspace_assistant
    }

    class RagService {
        answer stream_answer
    }

    acompletion_structured --> acompletion_with_fallback
    acompletion_structured --> parse_structured_response
    parse_structured_response --> extract_json_blob
    parse_structured_response ..> StructuredLLMParseError : raises
    acompletion_with_fallback --> acompletion_with_retry
    acompletion_with_retry ..> RETRYABLE_EXCEPTIONS : retries

    generate_note_tags --> acompletion_structured
    generate_file_metadata --> acompletion_structured
    AutomationDecisionEngine --> acompletion_structured
    call_model --> acompletion_with_fallback
    RagService --> acompletion_with_fallback

    note for acompletion_structured "Used by worker automation + governance"
    note for acompletion_with_fallback "Primary path for RAG agent titles integrations"
    note for acompletion_with_retry "Internal helper under fallback not the live entry"
```

---

## 13. Harness control plane (Slice 9H)

JWT → trusted context → AI budget gate → chat `RagService` or agent graph/tools. See [lld.md §4.19](../documentation/lld.md#419-ai-harness-hardening-slice-9h). **Not** multi-agent Slice 9.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RT as ai_routes chat or agent
    participant HP as ai/harness control_plane
    participant HC as HarnessContext
    participant RS as RagService
    participant G as workspace_assistant
    participant T as note tools

    C->>RT: POST /ai/chat* or /ai/agent*
    RT->>HP: bind trusted context + budget check
    HP->>HC: workspace user role from JWT
    alt over AI budget
        HP-->>RT: deny budget_exceeded
        RT-->>C: 429 or SSE budget_exceeded
    else allowed
        alt chat path
            RT->>RS: answer or stream_answer
            RS-->>RT: citations grounded
            RT-->>C: ChatResponse or SSE
        else agent path
            RT->>G: ainvoke or astream
            G->>T: tools overwrite tenant from HarnessContext
            T-->>G: tool results or HITL interrupt
            G-->>RT: AgentResponse or approval_required
            RT-->>C: JSON or SSE
        end
    end
```

---

## 14. Harness degrade and denials

Budget, provider unavailable, and checkpointer-down mutation fail-closed. Soft `/health/ai` may report checkpointer; it never fails hard `/health`.

```mermaid
flowchart TD
    Req[AI chat or agent request] --> Gate{Harness gate}
    Gate -->|budget over ceiling| B429[429 or SSE budget_exceeded<br/>no model call]
    Gate -->|Redis budget error| Open[Fail open log warn allow]
    Open --> Run[Run chat or agent]
    Gate -->|allowed| Run
    Run --> Providers{LLM candidates}
    Providers -->|429 or 5xx repeat| Cool[Provider cooldown then fallbacks]
    Cool --> Providers
    Providers -->|all exhausted| S503[503 or SSE unavailable]
    Providers -->|success| Ok[Answer or agent turn]
    Run --> Mut{Mutation tool create or update}
    Mut -->|checkpointer down| FailClosed[No commit fail closed]
    Mut -->|checkpointer up| HITL[HITL interrupt then resume or reject]
    Mut -->|search tool| Search[Search may continue]
```
