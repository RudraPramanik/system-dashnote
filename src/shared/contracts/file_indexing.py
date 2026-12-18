"""Terminal indexing states for an uploaded file.

Worker-owned. Existing rows stay null (legacy lag) because the columns
have no server default.
"""

PENDING = "pending"
EXTRACTING = "extracting"
EMBEDDING = "embedding"
READY = "ready"
FAILED = "failed"

NO_TEXT = "no_text"
PARSE_FAILED = "parse_failed"
PARSE_TIMEOUT = "parse_timeout"
EMBED_FAILED = "embed_failed"
EMBED_TIMEOUT = "embed_timeout"
AI_UNAVAILABLE = "ai_unavailable"
VECTOR_STORE_UNAVAILABLE = "vector_store_unavailable"

INDEX_MAX_TRIES = 2
