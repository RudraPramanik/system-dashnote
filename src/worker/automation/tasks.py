"""
Automation worker tasks for DashNoteSystem.

Task progression:
  handle_file_uploaded  → extract text → index vectors → generate metadata
  handle_note_created   → auto-tag note

Fan-out pattern:
  Each task does ONE job and enqueues the next task on success.
  This ensures retries are isolated — extract failure ≠ index failure.

Slice 7.1: stubs — log event receipt, no business logic yet
Slice 7.2: handle_file_uploaded gets extraction + DB persistence
Slice 7.3: fan-out to indexing + metadata generation + note tagging
"""
from __future__ import annotations

import logging

from pydantic import BaseModel, Field as PydanticField

logger = logging.getLogger(__name__)

_INDEX_MAX_TRIES = 2


def _job_try(ctx: dict) -> int:
    try:
        return int(ctx.get("job_try") or 1)
    except (TypeError, ValueError):
        return 1


async def _set_indexing_status(
    file_id: str,
    workspace_id: str,
    *,
    status: str,
    error: str | None,
) -> None:
    """Persist indexing state. Failures are logged and never re-raised."""
    import uuid

    import sqlalchemy as sa

    from core.database.session import AsyncSessionLocal

    try:
        async with AsyncSessionLocal() as db:
            from files.models import File

            await db.execute(
                sa.update(File)
                .where(
                    File.id == uuid.UUID(file_id),
                    File.workspace_id == int(workspace_id),
                )
                .values(indexing_status=status, indexing_error=error)
            )
            await db.commit()
    except Exception as exc:
        logger.error(
            "indexing status update failed",
            extra={"file_id": file_id, "status": status, "error": str(exc)},
        )


class FileMetadataAnalysis(BaseModel):
    """Structured output for file metadata generation."""

    summary: str = PydanticField(
        description="Concise, informative summary of the document content. 2-4 sentences."
    )
    tags: list[str] = PydanticField(
        description="Up to 5 lowercase keyword tags. Single words or short phrases."
    )


class NoteTagAnalysis(BaseModel):
    """Structured output for note auto-tagging."""

    tags: list[str] = PydanticField(
        description="Up to 5 lowercase keyword tags for the note. Single words or short phrases."
    )


async def handle_file_uploaded(ctx: dict, *, event_data: dict) -> None:
    """
    Step 1 of file automation: extract text from uploaded file binary.

    Flow:
      1. Parse event_data to get file_id, workspace_id, mime_type
      2. Load file metadata from DB to get storage path
      3. Download file binary from storage backend
      4. Extract text using FileParsingEngine
      5. Persist extracted_text to files table
      6. Enqueue fan-out tasks (added in Sub-step 7.3)
    """
    import uuid
    import asyncio
    import functools

    from shared.utils.parsers import FileParsingEngine
    from core.storage.client import get_storage
    from core.database.session import AsyncSessionLocal
    import sqlalchemy as sa

    # Parse event — model_dump(mode="json") flattens payload fields to top level (7.0)
    try:
        file_id = event_data.get("file_id")
        workspace_id = event_data.get("workspace_id")
        mime_type = event_data.get("mime_type", "text/plain")

        if not file_id or not workspace_id:
            logger.error(
                "handle_file_uploaded: missing file_id or workspace_id",
                extra={"event_data_keys": list(event_data.keys())},
            )
            return
    except Exception as e:
        logger.error("handle_file_uploaded: event_data parse failed", extra={"error": str(e)})
        return

    # Step 1: Load file record to get storage_key
    file_record = None
    async with AsyncSessionLocal() as db:
        try:
            from files.models import File
            result = await db.execute(
                sa.select(File).where(
                    File.id == uuid.UUID(file_id),
                    File.workspace_id == int(workspace_id),
                )
            )
            file_record = result.scalar_one_or_none()
        except Exception as e:
            logger.error(
                "handle_file_uploaded: DB lookup failed",
                extra={"file_id": file_id, "error": str(e)},
            )
            return

    if file_record is None:
        logger.warning(
            "handle_file_uploaded: file not found",
            extra={"file_id": file_id, "workspace_id": workspace_id},
        )
        return

    from config import get_settings
    from shared.contracts.file_indexing import (
        AI_UNAVAILABLE,
        EMBED_FAILED,
        EXTRACTING,
        FAILED,
        NO_TEXT,
        PARSE_FAILED,
        VECTOR_STORE_UNAVAILABLE,
    )

    settings = get_settings()
    await _set_indexing_status(
        file_id, workspace_id, status=EXTRACTING, error=None
    )
    if not settings.ai_enabled:
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=AI_UNAVAILABLE
        )
        return

    # Download, then extract. PDF uses a killable child process.
    try:
        storage = get_storage()
        file_bytes = await storage.download(file_record.storage_key)
    except Exception as e:
        logger.error(
            "handle_file_uploaded: storage download failed",
            extra={"file_id": file_id, "error": str(e)},
        )
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=PARSE_FAILED
        )
        return

    mime = (file_record.mime_type or mime_type or "").lower().strip()
    extracted_text = ""
    try:
        if mime == "application/pdf":
            from shared.utils.pdf_extract import extract_pdf_bounded

            extracted_text, parse_error = await extract_pdf_bounded(file_bytes)
            if parse_error:
                await _set_indexing_status(
                    file_id, workspace_id, status=FAILED, error=parse_error
                )
                return
        else:
            loop = asyncio.get_running_loop()
            extracted_text = await loop.run_in_executor(
                None,
                functools.partial(
                    FileParsingEngine.extract_text,
                    file_bytes,
                    file_record.mime_type,
                ),
            )
    except Exception as e:
        logger.error(
            "handle_file_uploaded: text extraction failed",
            extra={"file_id": file_id, "mime_type": file_record.mime_type, "error": str(e)},
        )
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=PARSE_FAILED
        )
        return

    async with AsyncSessionLocal() as db:
        try:
            from files.models import File
            await db.execute(
                sa.update(File)
                .where(
                    File.id == uuid.UUID(file_id),
                    File.workspace_id == int(workspace_id),
                )
                .values(extracted_text=extracted_text)
            )
            await db.commit()
            logger.info(
                "handle_file_uploaded: extracted_text saved",
                extra={
                    "file_id": file_id,
                    "chars_extracted": len(extracted_text),
                    "mime_type": mime_type,
                },
            )
        except Exception as e:
            logger.error(
                "handle_file_uploaded: DB update failed",
                extra={"file_id": file_id, "error": str(e)},
            )
            await _set_indexing_status(
                file_id, workspace_id, status=FAILED, error=PARSE_FAILED
            )
            return

    if not extracted_text or not extracted_text.strip():
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=NO_TEXT
        )
        return

    arq_pool = ctx.get("arq_pool")

    async def _enqueue_metadata() -> None:
        if not arq_pool:
            return
        await arq_pool.enqueue_job(
            "generate_file_metadata",
            file_id=file_id,
            workspace_id=workspace_id,
        )

    if not settings.qdrant_enabled:
        await _set_indexing_status(
            file_id,
            workspace_id,
            status=FAILED,
            error=VECTOR_STORE_UNAVAILABLE,
        )
        try:
            await _enqueue_metadata()
        except Exception as e:
            logger.error(
                "handle_file_uploaded: metadata enqueue failed",
                extra={"error": str(e)},
            )
        return

    if not arq_pool:
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=EMBED_FAILED
        )
        return

    try:
        await arq_pool.enqueue_job(
            "index_file_chunks",
            file_id=file_id,
            workspace_id=workspace_id,
            created_by=event_data.get("uploaded_by", ""),
            is_private=event_data.get("is_private", False),
        )
        await _enqueue_metadata()
        logger.info(
            "handle_file_uploaded: fan-out jobs enqueued",
            extra={"file_id": file_id},
        )
    except Exception as e:
        logger.error(
            "handle_file_uploaded: fan-out enqueue failed",
            extra={"error": str(e)},
        )
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=EMBED_FAILED
        )


async def handle_note_created(ctx: dict, *, event_data: dict) -> None:
    """
    Triggered when a note is created.
    Full implementation added in Sub-step 7.3.
    """
    logger.info(
        "handle_note_created received",
        extra={
            "event_type": event_data.get("event_type"),
            "note_id": event_data.get("note_id"),
            "workspace_id": event_data.get("workspace_id"),
        },
    )
    # --- AI Slice 7.3: fan-out to note tagging ---
    from config import get_settings

    settings = get_settings()
    arq_pool = ctx.get("arq_pool")
    if arq_pool and settings.ai_enabled:
        try:
            await arq_pool.enqueue_job(
                "generate_note_tags",
                note_id=event_data.get("note_id"),
                workspace_id=event_data.get("workspace_id"),
                content=event_data.get("content", ""),
                title=event_data.get("title", ""),
            )
        except Exception as e:
            logger.error(
                "handle_note_created: fan-out enqueue failed",
                extra={"error": str(e)},
            )


async def handle_note_updated(ctx: dict, *, event_data: dict) -> None:
    """Triggered when note content changes. Stub for future use."""
    logger.info("handle_note_updated received", extra={"event_data": event_data})


async def handle_file_deleted(ctx: dict, *, event_data: dict) -> None:
    """Triggered when a file is deleted. Stub for Qdrant vector cleanup."""
    logger.info("handle_file_deleted received", extra={"event_data": event_data})
    # TODO: delete file vectors from QDRANT_FILES_COLLECTION


async def index_file_chunks(
    ctx: dict,
    *,
    file_id: str,
    workspace_id: str,
    created_by: str,
    is_private: bool,
) -> None:
    """
    Embed and index file extracted_text into QDRANT_FILES_COLLECTION.
    Reuses EmbeddingPipeline (Slice 1) + FileVectorIndexer (7.0) — no raw Qdrant in task.
    """
    import uuid

    import sqlalchemy as sa

    from ai.embeddings.factory import get_embedding_provider
    from ai.retrieval.indexer import FileVectorIndexer
    from ai.workflows.pipeline import EmbeddingPipeline
    from config import get_settings
    from core.database.session import AsyncSessionLocal

    from shared.contracts.file_indexing import (
        AI_UNAVAILABLE,
        EMBED_FAILED,
        EMBED_TIMEOUT,
        EMBEDDING,
        FAILED,
        NO_TEXT,
        READY,
        VECTOR_STORE_UNAVAILABLE,
    )

    settings = get_settings()
    if not settings.ai_enabled:
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=AI_UNAVAILABLE
        )
        return
    if not settings.qdrant_enabled:
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=VECTOR_STORE_UNAVAILABLE
        )
        return

    await _set_indexing_status(
        file_id, workspace_id, status=EMBEDDING, error=None
    )

    file_name = "Untitled File"
    extracted_text = None
    async with AsyncSessionLocal() as db:
        try:
            from files.models import File

            result = await db.execute(
                sa.select(File.extracted_text, File.name).where(
                    File.id == uuid.UUID(file_id),
                    File.workspace_id == int(workspace_id),
                )
            )
            row = result.first()
            if row:
                extracted_text = row.extracted_text
                file_name = row.name or file_name
        except Exception as e:
            logger.error("index_file_chunks: DB load failed", extra={"error": str(e)})
            await _set_indexing_status(
                file_id, workspace_id, status=FAILED, error=EMBED_FAILED
            )
            return

    if not extracted_text or not extracted_text.strip():
        logger.info("index_file_chunks: no text to index", extra={"file_id": file_id})
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=NO_TEXT
        )
        return

    content = extracted_text[: settings.FILE_INDEX_MAX_CHARS]
    try:
        provider = await get_embedding_provider()
        pipeline = EmbeddingPipeline(provider=provider, redis=ctx.get("redis"))
        result = await pipeline.process_note(
            note_id=file_id,
            workspace_id=workspace_id,
            created_by=created_by,
            is_private=is_private,
            title=file_name,
            content=content,
            metadata={"source_type": "file", "title": file_name},
        )
        if not result.embedded_chunks:
            await _set_indexing_status(
                file_id, workspace_id, status=FAILED, error=EMBED_FAILED
            )
            return

        indexer = FileVectorIndexer(workspace_id)
        count = await indexer.index_file_chunks(file_id, result.embedded_chunks)
        await _set_indexing_status(
            file_id, workspace_id, status=READY, error=None
        )
        logger.info(
            "index_file_chunks complete",
            extra={
                "file_id": file_id,
                "chunks_indexed": count,
                "collection": settings.QDRANT_FILES_COLLECTION,
            },
        )
    except Exception as e:
        from ai.embeddings.base import EmbeddingProviderError
        from ai.retrieval.errors import VectorStoreError

        logger.error(
            "index_file_chunks failed",
            extra={"file_id": file_id, "error": str(e), "job_try": _job_try(ctx)},
        )
        retryable = False
        error_code = EMBED_FAILED
        if isinstance(e, EmbeddingProviderError):
            retryable = bool(e.retryable)
            if e.timed_out:
                error_code = EMBED_TIMEOUT
        elif isinstance(e, VectorStoreError):
            retryable = bool(e.retryable)
            error_code = VECTOR_STORE_UNAVAILABLE
        if retryable and _job_try(ctx) < _INDEX_MAX_TRIES:
            raise
        await _set_indexing_status(
            file_id, workspace_id, status=FAILED, error=error_code
        )


async def generate_file_metadata(
    ctx: dict,
    *,
    file_id: str,
    workspace_id: str,
) -> None:
    """
    Generate AI summary and tags for a file using structured LLM output.
    Non-destructive — safe to retry. No governance check needed.
    Triggered by handle_file_uploaded fan-out.
    """
    import uuid

    import sqlalchemy as sa

    from config import get_settings
    from core.database.session import AsyncSessionLocal

    settings = get_settings()
    if not settings.ai_enabled:
        return

    async with AsyncSessionLocal() as db:
        try:
            from files.models import File

            result = await db.execute(
                sa.select(File.extracted_text).where(
                    File.id == uuid.UUID(file_id),
                    File.workspace_id == int(workspace_id),
                )
            )
            row = result.first()
            extracted_text = row.extracted_text if row else None
        except Exception as e:
            logger.error(
                "generate_file_metadata: DB load failed",
                extra={"error": str(e)},
            )
            return

    if not extracted_text or not extracted_text.strip():
        logger.info("generate_file_metadata: no text", extra={"file_id": file_id})
        return

    context_text = extracted_text[:6000]

    from shared.llm.retry import FATAL_EXCEPTIONS, is_retryable
    from shared.llm.structured import StructuredLLMParseError, acompletion_structured

    try:
        parsed = await acompletion_structured(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a document analyst. Generate a concise summary and "
                        "relevant keyword tags for the provided document content. "
                        "Base everything strictly on the provided text. No external knowledge."
                    ),
                },
                {
                    "role": "user",
                    "content": f"Document content:\n\n{context_text}\n\nGenerate summary and tags.",
                },
            ],
            schema=FileMetadataAnalysis,
            max_tokens=settings.LLM_STRUCTURED_MAX_TOKENS_METADATA,
        )
    except FATAL_EXCEPTIONS as e:
        logger.error(
            "[AUTOMATION_LLM_AUTH_FAIL] generate_file_metadata: permanent LLM error",
            extra={"error": str(e)},
        )
        return
    except StructuredLLMParseError:
        raise
    except Exception as e:
        if is_retryable(e):
            raise
        logger.error(
            "generate_file_metadata: LLM call failed",
            extra={"error": str(e)},
        )
        return

    async with AsyncSessionLocal() as db:
        try:
            from files.models import File

            await db.execute(
                sa.update(File)
                .where(
                    File.id == uuid.UUID(file_id),
                    File.workspace_id == int(workspace_id),
                )
                # Metadata must not touch indexing_status or indexing_error.
                .values(summary=parsed.summary, tags=parsed.tags)
            )
            await db.commit()
            logger.info(
                "generate_file_metadata complete",
                extra={"file_id": file_id, "tags": parsed.tags},
            )
        except Exception as e:
            logger.error(
                "generate_file_metadata: DB update failed",
                extra={"error": str(e)},
            )


async def generate_note_tags(
    ctx: dict,
    *,
    note_id: str,
    workspace_id: str,
    content: str,
    title: str,
) -> None:
    """
    Auto-tag a note using structured LLM output.
    Non-destructive — safe to retry. No governance check needed.
    Triggered by handle_note_created fan-out.
    """
    import sqlalchemy as sa

    from config import get_settings
    from core.database.session import AsyncSessionLocal
    from shared.llm.retry import FATAL_EXCEPTIONS, is_retryable
    from shared.llm.structured import StructuredLLMParseError, acompletion_structured

    settings = get_settings()
    if not settings.ai_enabled:
        return

    context_text = f"Title: {title}\n\n{content[:3000]}"

    try:
        parsed = await acompletion_structured(
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Generate relevant keyword tags for the note. "
                        "Base tags strictly on content provided."
                    ),
                },
                {"role": "user", "content": context_text},
            ],
            schema=NoteTagAnalysis,
            max_tokens=settings.LLM_STRUCTURED_MAX_TOKENS_TAGS,
        )
    except FATAL_EXCEPTIONS as e:
        logger.error(
            "[AUTOMATION_LLM_AUTH_FAIL] generate_note_tags: permanent LLM error",
            extra={"error": str(e)},
        )
        return
    except StructuredLLMParseError:
        raise
    except Exception as e:
        if is_retryable(e):
            raise
        logger.error("generate_note_tags: LLM call failed", extra={"error": str(e)})
        return

    async with AsyncSessionLocal() as db:
        try:
            from notes.models import Note

            await db.execute(
                sa.update(Note)
                .where(
                    Note.id == int(note_id),
                    Note.workspace_id == int(workspace_id),
                )
                .values(tags=parsed.tags)
            )
            await db.commit()
            logger.info(
                "generate_note_tags complete",
                extra={"note_id": note_id, "tags": parsed.tags},
            )
        except Exception as e:
            logger.error(
                "generate_note_tags: DB update failed",
                extra={"error": str(e)},
            )
