## ADDED Requirements

### Requirement: User-visible answers omit internal citation bookkeeping
RAG answers shown to the user MUST NOT contain internal chunk tags or a cited-chunk-id dump. This applies to each streamed token frame, to the assistant message stored on the thread, and to the `answer` text of a non-streaming chat response. The patterns covered are `[CHUNK:…]` (a chunk id wrapped in that tag) and a `cited_chunk_ids` list, including a list that is cut off before it closes. A tag split across tokens MUST NOT appear partially in any yielded frame. Removing these patterns MUST NOT drop the rest of the answer or the citation metadata. Sources stay on the existing citation payload (`metadata` for streams, the citations array for non-streaming chat). The hidden prompt context MAY still carry chunk ids for grounding.

#### Scenario: Streamed answer hides chunk tags
- **GIVEN** retrieved context that the model would otherwise cite with `[CHUNK:<uuid>]`
- **WHEN** a client completes `POST /ai/chat/stream`
- **THEN** no token frame contains `[CHUNK:` or `cited_chunk_ids`
- **AND** the final `metadata` event still includes citations for the retrieved sources

#### Scenario: A tag split across tokens never flashes
- **GIVEN** a model stream whose chunk tag arrives in more than one token
- **WHEN** the server forwards the stream
- **THEN** the client receives the surrounding words without the tag and without a dangling `[CHUNK` fragment

#### Scenario: Reopened thread matches what was streamed
- **GIVEN** a streamed turn that contained internal tags in the raw model output
- **WHEN** the client later loads that thread's messages
- **THEN** the stored assistant content has the same tags removed
- **AND** the citations saved with that message are still present

#### Scenario: Non-streaming answer field is scrubbed
- **GIVEN** a non-streaming `POST /ai/chat` whose model output put chunk tags inside the answer text
- **WHEN** the response is returned
- **THEN** the `answer` string has those tags removed
- **AND** citations are still drawn from the retrieved set

#### Scenario: Previously stored messages are not rewritten
- **GIVEN** an assistant message saved before this behavior, still containing `[CHUNK:…]`
- **WHEN** the client loads that thread
- **THEN** the stored content is returned unchanged
