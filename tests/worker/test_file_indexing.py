"""File ingest ends ready or failed, and does not change hard health."""

import inspect
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from sqlalchemy.sql.dml import Update

from ai.embeddings.base import EmbeddingProviderError
from core.health import deep_health
from shared.contracts.file_indexing import (
    AI_UNAVAILABLE,
    EMBED_TIMEOUT,
    EMBEDDING,
    EXTRACTING,
    FAILED,
    NO_TEXT,
    READY,
    VECTOR_STORE_UNAVAILABLE,
)
from worker.automation.tasks import (
    FileMetadataAnalysis,
    generate_file_metadata,
    handle_file_uploaded,
    index_file_chunks,
)


def _session(row):
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = row
    result.first.return_value = row
    db.execute = AsyncMock(return_value=result)
    db.commit = AsyncMock()
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=db)
    cm.__aexit__ = AsyncMock(return_value=None)
    factory = MagicMock(return_value=cm)
    return factory, db


def _settings(*, ai: bool, qdrant: bool) -> MagicMock:
    settings = MagicMock()
    settings.ai_enabled = ai
    settings.qdrant_enabled = qdrant
    settings.FILE_INDEX_MAX_CHARS = 80000
    settings.QDRANT_FILES_COLLECTION = "files_chunks"
    settings.LLM_STRUCTURED_MAX_TOKENS_METADATA = 512
    return settings


@pytest.mark.asyncio
async def test_scanned_pdf_fails_no_text_and_does_not_enqueue():
    record = SimpleNamespace(storage_key="k", mime_type="application/pdf", name="scan.pdf")
    factory, _db = _session(record)
    statuses: list[tuple[str, str | None]] = []

    async def _status(file_id, workspace_id, *, status, error):
        del file_id, workspace_id
        statuses.append((status, error))

    pool = AsyncMock()
    storage = MagicMock()
    storage.download = AsyncMock(return_value=b"%PDF")

    with (
        patch("config.get_settings", return_value=_settings(ai=True, qdrant=True)),
        patch("core.database.session.AsyncSessionLocal", factory),
        patch("worker.automation.tasks._set_indexing_status", _status),
        patch("core.storage.client.get_storage", return_value=storage),
        patch(
            "shared.utils.pdf_extract.extract_pdf_bounded",
            new_callable=AsyncMock,
            return_value=("", None),
        ),
    ):
        await handle_file_uploaded(
            {"arq_pool": pool},
            event_data={
                "file_id": str(uuid4()),
                "workspace_id": "9",
                "mime_type": "application/pdf",
                "uploaded_by": "1",
                "is_private": False,
            },
        )

    assert (EXTRACTING, None) in statuses
    assert statuses[-1] == (FAILED, NO_TEXT)
    pool.enqueue_job.assert_not_called()


@pytest.mark.asyncio
async def test_index_file_chunks_ready_after_upsert():
    row = SimpleNamespace(extracted_text="A real text layer " * 20, name="paper.pdf")
    factory, _db = _session(row)
    statuses: list[tuple[str, str | None]] = []

    async def _status(file_id, workspace_id, *, status, error):
        del file_id, workspace_id
        statuses.append((status, error))

    pipeline = MagicMock()
    pipeline.process_note = AsyncMock(
        return_value=SimpleNamespace(embedded_chunks=[object()])
    )
    pipeline_cls = MagicMock(return_value=pipeline)
    indexer = MagicMock()
    indexer.index_file_chunks = AsyncMock(return_value=1)
    indexer_cls = MagicMock(return_value=indexer)

    with (
        patch("config.get_settings", return_value=_settings(ai=True, qdrant=True)),
        patch("core.database.session.AsyncSessionLocal", factory),
        patch("worker.automation.tasks._set_indexing_status", _status),
        patch("ai.embeddings.factory.get_embedding_provider", new_callable=AsyncMock),
        patch("ai.workflows.pipeline.EmbeddingPipeline", pipeline_cls),
        patch("ai.retrieval.indexer.FileVectorIndexer", indexer_cls),
    ):
        await index_file_chunks(
            {"job_try": 1, "redis": None},
            file_id=str(uuid4()),
            workspace_id="9",
            created_by="1",
            is_private=False,
        )

    assert (EMBEDDING, None) in statuses
    assert statuses[-1] == (READY, None)
    content = pipeline.process_note.await_args.kwargs["content"]
    assert len(content) <= 80000
    indexer.index_file_chunks.assert_awaited()


@pytest.mark.asyncio
async def test_last_embed_timeout_fails_without_reraise():
    row = SimpleNamespace(extracted_text="text " * 30, name="paper.pdf")
    factory, _db = _session(row)
    statuses: list[tuple[str, str | None]] = []

    async def _status(file_id, workspace_id, *, status, error):
        del file_id, workspace_id
        statuses.append((status, error))

    pipeline = MagicMock()
    pipeline.process_note = AsyncMock(
        side_effect=EmbeddingProviderError(
            "timed out",
            provider="fake",
            retryable=True,
            timed_out=True,
        )
    )

    with (
        patch("config.get_settings", return_value=_settings(ai=True, qdrant=True)),
        patch("core.database.session.AsyncSessionLocal", factory),
        patch("worker.automation.tasks._set_indexing_status", _status),
        patch("ai.embeddings.factory.get_embedding_provider", new_callable=AsyncMock),
        patch("ai.workflows.pipeline.EmbeddingPipeline", return_value=pipeline),
    ):
        await index_file_chunks(
            {"job_try": 2, "redis": None},
            file_id=str(uuid4()),
            workspace_id="9",
            created_by="1",
            is_private=False,
        )

    assert statuses[-1] == (FAILED, EMBED_TIMEOUT)


@pytest.mark.asyncio
async def test_ai_disabled_and_qdrant_down_are_terminal_and_health_stays_hard():
    record = SimpleNamespace(storage_key="k", mime_type="application/pdf", name="a.pdf")
    factory, _db = _session(record)
    statuses: list[tuple[str, str | None]] = []

    async def _status(file_id, workspace_id, *, status, error):
        del file_id, workspace_id
        statuses.append((status, error))

    with (
        patch("config.get_settings", return_value=_settings(ai=False, qdrant=False)),
        patch("core.database.session.AsyncSessionLocal", factory),
        patch("worker.automation.tasks._set_indexing_status", _status),
    ):
        await handle_file_uploaded(
            {"arq_pool": AsyncMock()},
            event_data={
                "file_id": str(uuid4()),
                "workspace_id": "9",
                "mime_type": "application/pdf",
            },
        )

    assert statuses[-1] == (FAILED, AI_UNAVAILABLE)

    statuses.clear()
    text_row = SimpleNamespace(extracted_text="hello " * 20, name="a.pdf")
    text_factory, _db = _session(text_row)
    with (
        patch("config.get_settings", return_value=_settings(ai=True, qdrant=False)),
        patch("core.database.session.AsyncSessionLocal", text_factory),
        patch("worker.automation.tasks._set_indexing_status", _status),
    ):
        await index_file_chunks(
            {"job_try": 1},
            file_id=str(uuid4()),
            workspace_id="9",
            created_by="1",
            is_private=False,
        )

    assert statuses[-1] == (FAILED, VECTOR_STORE_UNAVAILABLE)

    statuses.clear()
    record = SimpleNamespace(storage_key="k", mime_type="text/plain", name="note.txt")
    factory, _db = _session(record)
    pool = AsyncMock()
    storage = MagicMock()
    storage.download = AsyncMock(return_value=b"hello from a text file")
    with (
        patch("config.get_settings", return_value=_settings(ai=True, qdrant=False)),
        patch("core.database.session.AsyncSessionLocal", factory),
        patch("worker.automation.tasks._set_indexing_status", _status),
        patch("core.storage.client.get_storage", return_value=storage),
    ):
        await handle_file_uploaded(
            {"arq_pool": pool},
            event_data={
                "file_id": str(uuid4()),
                "workspace_id": "9",
                "mime_type": "text/plain",
                "uploaded_by": "1",
                "is_private": False,
            },
        )

    assert statuses[-1] == (FAILED, VECTOR_STORE_UNAVAILABLE)
    enqueued = [call.kwargs.get("file_id") or call.args for call in pool.enqueue_job.await_args_list]
    names = [call.args[0] for call in pool.enqueue_job.await_args_list]
    assert "index_file_chunks" not in names
    assert "generate_file_metadata" in names
    del enqueued
    source = inspect.getsource(deep_health)
    assert "_probe_qdrant" not in source
    assert "check_database" in source
    assert "check_redis" in source


@pytest.mark.asyncio
async def test_generate_file_metadata_does_not_write_indexing_columns():
    row = SimpleNamespace(extracted_text="Document body about widgets.")
    factory, db = _session(row)
    with (
        patch("config.get_settings", return_value=_settings(ai=True, qdrant=True)),
        patch("core.database.session.AsyncSessionLocal", factory),
        patch(
            "shared.llm.structured.acompletion_structured",
            new_callable=AsyncMock,
            return_value=FileMetadataAnalysis(summary="Widgets.", tags=["widgets"]),
        ),
    ):
        await generate_file_metadata({}, file_id=str(uuid4()), workspace_id="9")

    updates = [
        call.args[0]
        for call in db.execute.await_args_list
        if call.args and isinstance(call.args[0], Update)
    ]
    assert updates
    params = updates[-1].compile().params
    assert "indexing_status" not in params
    assert "indexing_error" not in params
    assert params["summary"] == "Widgets."
