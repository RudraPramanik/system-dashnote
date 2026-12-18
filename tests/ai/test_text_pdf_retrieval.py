"""A text PDF that reaches ready is returned by WorkspaceVectorSearch."""

import inspect
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from ai.embeddings.base import BaseEmbeddingProvider
from ai.retrieval.wrapper import WorkspaceVectorSearch
from ai.services.rag_service import RagService
from ai.tools.note_tools import _search_notes
from ai_routes.agent import AgentRequest
from ai_routes.chat import ChatRequest
from shared.contracts.file_indexing import READY
from shared.utils.parsers import FileParsingEngine
from worker.automation.tasks import index_file_chunks

PHRASE = "the old man and the sea sailed past the harbor for many quiet days"


def _text_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    parts = [b"%PDF-1.4\n"]
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(sum(len(part) for part in parts))
        parts.append(f"{number} 0 obj\n".encode("ascii") + body + b"\nendobj\n")
    xref_at = sum(len(part) for part in parts)
    xref = [f"xref\n0 {len(objects) + 1}\n".encode("ascii"), b"0000000000 65535 f \n"]
    for offset in offsets[1:]:
        xref.append(f"{offset:010d} 00000 n \n".encode("ascii"))
    trailer = (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_at}\n%%EOF\n"
    ).encode("ascii")
    return b"".join(parts + xref + [trailer])


class _PhraseEmbedder(BaseEmbeddingProvider):
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [
            [1.0, 0.0] if PHRASE in text.lower() else [0.0, 1.0]
            for text in texts
        ]

    def get_model_name(self) -> str:
        return "fake"

    def get_dimension(self) -> int:
        return 2


class _StoredPoint:
    def __init__(self, point_id: str, vector: list[float], payload: dict) -> None:
        self.id = point_id
        self.vector = vector
        self.payload = payload
        self.score = 0.0


class _MemoryQdrant:
    def __init__(self) -> None:
        self.points: dict[str, list[_StoredPoint]] = {}

    async def upsert(self, *, collection_name: str, points: list, wait: bool = True) -> None:
        del wait
        bucket = self.points.setdefault(collection_name, [])
        for point in points:
            bucket[:] = [item for item in bucket if item.id != point.id]
            bucket.append(
                _StoredPoint(str(point.id), list(point.vector), dict(point.payload))
            )

    async def delete(self, **_kwargs: object) -> None:
        return None

    async def query_points(
        self,
        *,
        collection_name: str,
        query: list[float],
        query_filter: object,
        limit: int,
        score_threshold: float,
        with_payload: bool,
    ):
        del with_payload
        workspace_id = query_filter.must[0].match.value  # type: ignore[attr-defined]
        hits: list[_StoredPoint] = []
        for point in self.points.get(collection_name, []):
            if str(point.payload.get("workspace_id")) != str(workspace_id):
                continue
            score = 0.95 if list(point.vector) == list(query) else 0.05
            if score < score_threshold:
                continue
            found = _StoredPoint(point.id, point.vector, point.payload)
            found.score = score
            hits.append(found)
        hits.sort(key=lambda item: item.score, reverse=True)
        return SimpleNamespace(points=hits[:limit])


def _settings() -> MagicMock:
    settings = MagicMock()
    settings.ai_enabled = True
    settings.qdrant_enabled = True
    settings.FILE_INDEX_MAX_CHARS = 80000
    settings.EMBEDDING_BATCH_SIZE = 16
    settings.QDRANT_FILES_COLLECTION = "files_chunks"
    settings.QDRANT_NOTES_COLLECTION = "notes_chunks"
    return settings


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
    return MagicMock(return_value=cm)


@pytest.mark.asyncio
async def test_text_pdf_reaches_ready_and_search_returns_its_chunk():
    extracted = FileParsingEngine.extract_pdf(_text_pdf(PHRASE), max_pages=5)
    assert PHRASE in extracted.lower()

    file_id = str(uuid4())
    workspace_id = "42"
    row = SimpleNamespace(extracted_text=extracted, name="oldmansea.pdf")
    statuses: list[tuple[str, str | None]] = []

    async def _status(_file_id, _workspace_id, *, status, error):
        statuses.append((status, error))

    memory = _MemoryQdrant()
    settings = _settings()

    async def _provider():
        return _PhraseEmbedder()

    with (
        patch("config.get_settings", return_value=settings),
        patch("core.database.session.AsyncSessionLocal", _session(row)),
        patch("worker.automation.tasks._set_indexing_status", _status),
        patch("ai.embeddings.factory.get_embedding_provider", _provider),
        patch("ai.retrieval.workspace_search.get_settings", return_value=settings),
        patch(
            "ai.retrieval.workspace_search.get_async_qdrant_client",
            new_callable=AsyncMock,
            return_value=memory,
        ),
        patch("ai.retrieval.workspace_search.ensure_files_collection", new_callable=AsyncMock),
    ):
        await index_file_chunks(
            {"job_try": 1, "redis": None},
            file_id=file_id,
            workspace_id=workspace_id,
            created_by="7",
            is_private=True,
        )

    assert statuses[-1] == (READY, None)
    stored = memory.points["files_chunks"]
    assert stored
    assert stored[0].payload["workspace_id"] == workspace_id
    assert stored[0].payload["file_id"] == file_id
    assert PHRASE in str(stored[0].payload["text"]).lower()

    async def _search(query_text: str, *, workspace: str):
        with (
            patch("ai.retrieval.wrapper.get_embedding_provider", _provider),
            patch(
                "ai.retrieval.wrapper.get_async_qdrant_client",
                new_callable=AsyncMock,
                return_value=memory,
            ),
            patch("ai.retrieval.wrapper.ensure_notes_collection", new_callable=AsyncMock),
            patch("ai.retrieval.wrapper.ensure_files_collection", new_callable=AsyncMock),
            patch("ai.retrieval.wrapper.get_settings", return_value=settings),
        ):
            return await WorkspaceVectorSearch().search(
                query_text=query_text,
                workspace_id=workspace,
                user_id="7",
                role="owner",
                limit=5,
            )

    hits = await _search(f"what does {PHRASE} say", workspace=workspace_id)
    assert any(hit.source_type == "file" and hit.file_id == file_id for hit in hits)
    assert PHRASE in hits[0].chunk_text.lower()

    other_workspace = await _search(f"what does {PHRASE} say", workspace="999")
    assert other_workspace == []

    unrelated = await _search("football finals in qatar", workspace=workspace_id)
    assert unrelated == []


def test_chat_and_agent_search_stay_on_the_wrapper():
    assert "_searcher.search" in inspect.getsource(RagService.answer)
    assert "_searcher.search" in inspect.getsource(RagService.stream_answer)
    assert "get_rag_service" in inspect.getsource(_search_notes)
    for model in (ChatRequest, AgentRequest):
        assert "workspace_id" not in model.model_fields
        assert "file_id" not in model.model_fields
