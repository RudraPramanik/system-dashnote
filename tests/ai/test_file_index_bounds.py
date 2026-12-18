"""Bounded file embedding: per-batch cache resume and files collection."""

from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from ai.embeddings.base import EmbeddedChunk, EmbeddingProviderError
from ai.embeddings.chunker import ChunkResult
from ai.workflows.pipeline import EmbeddingPipeline


class _MemRedis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def setex(self, key: str, ttl: int, value: str) -> None:
        del ttl
        self.data[key] = value


class _FakeProvider:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def get_model_name(self) -> str:
        return "fake"

    def get_dimension(self) -> int:
        return 2

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        if len(self.calls) == 2:
            raise EmbeddingProviderError(
                "timed out",
                provider="fake",
                retryable=True,
                timed_out=True,
            )
        return [[0.1, 0.2] for _ in texts]


@pytest.fixture
def tight_chunks():
    from config import settings

    saved = (
        settings.CHUNK_SIZE,
        settings.CHUNK_OVERLAP,
        settings.CHUNK_MIN_LENGTH,
        settings.EMBEDDING_BATCH_SIZE,
        settings.EMBEDDING_CACHE_ENABLED,
    )
    settings.CHUNK_SIZE = 200
    settings.CHUNK_OVERLAP = 0
    settings.CHUNK_MIN_LENGTH = 10
    settings.EMBEDDING_BATCH_SIZE = 1
    settings.EMBEDDING_CACHE_ENABLED = True
    yield
    (
        settings.CHUNK_SIZE,
        settings.CHUNK_OVERLAP,
        settings.CHUNK_MIN_LENGTH,
        settings.EMBEDDING_BATCH_SIZE,
        settings.EMBEDDING_CACHE_ENABLED,
    ) = saved


def _two_chunks(note_id: str) -> list[ChunkResult]:
    return [
        ChunkResult(
            chunk_id="chunk-alpha",
            note_id=note_id,
            chunk_index=0,
            text="ALPHA unique",
            char_start=0,
            char_end=12,
            token_estimate=2,
        ),
        ChunkResult(
            chunk_id="chunk-beta",
            note_id=note_id,
            chunk_index=1,
            text="BETA unique",
            char_start=13,
            char_end=24,
            token_estimate=2,
        ),
    ]


@pytest.mark.asyncio
async def test_timed_out_batch_is_cached_and_skipped_on_retry(tight_chunks):
    del tight_chunks
    provider = _FakeProvider()
    redis = _MemRedis()
    pipeline = EmbeddingPipeline(provider=provider, redis=redis)
    pipeline._chunker.chunk_note = lambda note_id, title, content: _two_chunks(note_id)

    with pytest.raises(EmbeddingProviderError) as exc_info:
        await pipeline.process_note(
            note_id="file-1",
            workspace_id="9",
            created_by="1",
            is_private=False,
            title="Paper",
            content="ALPHA unique\n\nBETA unique",
        )
    assert exc_info.value.timed_out is True
    assert provider.calls == [["ALPHA unique"], ["BETA unique"]]

    await pipeline.process_note(
        note_id="file-1",
        workspace_id="9",
        created_by="1",
        is_private=False,
        title="Paper",
        content="ALPHA unique\n\nBETA unique",
    )
    assert provider.calls[2] == ["BETA unique"]
    assert "ALPHA unique" not in provider.calls[2]


@pytest.mark.asyncio
async def test_file_upsert_targets_files_collection(monkeypatch):
    from ai.retrieval.workspace_search import WorkspaceFileVectorIndex
    from config import get_settings

    client = AsyncMock()

    async def _ensure() -> None:
        return None

    monkeypatch.setattr(
        "ai.retrieval.workspace_search.ensure_files_collection",
        _ensure,
    )
    index = WorkspaceFileVectorIndex("9", client=client)
    chunk = EmbeddedChunk(
        chunk_id=str(uuid4()),
        note_id="file-1",
        workspace_id="9",
        created_by="1",
        is_private=False,
        chunk_index=0,
        chunk_text="alpha",
        token_count=1,
        vector=[0.1, 0.2],
    )
    await index.upsert_chunks([chunk])
    collection = client.upsert.await_args.kwargs["collection_name"]
    settings = get_settings()
    assert collection == settings.QDRANT_FILES_COLLECTION
    assert collection != settings.QDRANT_NOTES_COLLECTION
