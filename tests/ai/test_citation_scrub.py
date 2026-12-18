"""User-visible RAG answers must not leak internal citation tags."""
from __future__ import annotations

from ai.prompts.rag import (
    RAG_STREAM_INSTRUCTION,
    CitationStreamFilter,
    build_rag_user_message,
    scrub_internal_citations,
)

CHUNK = "3c3a9b4f-600a-5f6f-afd1-d6ad91385431"
OTHER = "7081c685-a8fa-54be-8b65-203b29716205"


def test_scrub_removes_inline_chunk_tag_and_keeps_words() -> None:
    raw = (
        f"Input text is broken into tokens [CHUNK:{CHUNK}]. "
        f"Each token is mapped [CHUNK:{CHUNK}]."
    )
    cleaned = scrub_internal_citations(raw, final=True)
    assert "[CHUNK:" not in cleaned
    assert "tokens." in cleaned
    assert "mapped." in cleaned
    assert "broken into tokens" in cleaned


def test_scrub_removes_closed_and_unclosed_cited_dump() -> None:
    closed = f"Key insight.\n[cited_chunk_ids: {CHUNK}, {OTHER}]"
    open_dump = f"Key insight.\n[cited_chunk_ids: {CHUNK}, {OTHER}...."
    assert scrub_internal_citations(closed, final=True) == "Key insight."
    assert scrub_internal_citations(open_dump, final=True) == "Key insight."
    assert "cited_chunk_ids" not in scrub_internal_citations(open_dump, final=True)


def test_scrub_leaves_ordinary_brackets() -> None:
    raw = "See item [1] and the note [draft]."
    assert scrub_internal_citations(raw, final=True) == raw


def test_stream_filter_rewrites_a_split_tag_as_a_reference() -> None:
    chunks = [
        {"chunk_id": CHUNK, "title": "LLM notes"},
        {"chunk_id": OTHER, "title": "Attention"},
    ]
    pieces = [
        "broken into tokens ",
        "[CHU",
        f"NK:{CHUNK}",
        "]. Next sentence.",
    ]
    filt = CitationStreamFilter(chunks)
    visible = "".join([filt.push(piece) for piece in pieces] + [filt.flush()])
    assert "[CHUNK:" not in visible
    assert CHUNK not in visible
    assert "[Reference 1]" in visible
    assert "broken into tokens [Reference 1]." in visible
    assert "References" in visible
    assert "1. LLM notes" in visible
    assert "2. Attention" not in visible


def test_numbered_context_hides_the_chunk_id() -> None:
    message = build_rag_user_message(
        "What is an embedding?",
        [{"chunk_id": CHUNK, "title": "LLM notes", "text": "Embeddings are vectors."}],
        numbered=True,
    )
    assert "[Reference 1]" in message
    assert CHUNK not in message
    assert "LLM notes" in message


def test_stream_filter_hides_a_tag_split_across_tokens() -> None:
    pieces = [
        "broken into tokens ",
        "[CHU",
        f"NK:{CHUNK}",
        "]. Next sentence.",
    ]
    filt = CitationStreamFilter()
    yielded = [filt.push(piece) for piece in pieces]
    yielded.append(filt.flush())
    visible = "".join(yielded)
    assert visible == scrub_internal_citations("".join(pieces), final=True)
    assert all("[CHUNK" not in part and "cited_chunk_ids" not in part for part in yielded)
    assert "broken into tokens." in visible
    assert "Next sentence." in visible


def test_stream_filter_drops_a_trailing_unclosed_dump() -> None:
    pieces = [
        "Key insight. ",
        "[cited_chu",
        f"nk_ids: {CHUNK}, {OTHER}....",
    ]
    filt = CitationStreamFilter()
    yielded = [filt.push(piece) for piece in pieces]
    yielded.append(filt.flush())
    visible = "".join(yielded)
    assert "cited_chunk_ids" not in visible
    assert "[CHUNK" not in visible
    assert visible == "Key insight."
    assert visible == scrub_internal_citations("".join(pieces), final=True)


def test_streaming_instruction_forbids_tags_context_keeps_them() -> None:
    assert "Never write" in RAG_STREAM_INSTRUCTION
    assert "[CHUNK:" in RAG_STREAM_INSTRUCTION
    assert "cited_chunk_ids" in RAG_STREAM_INSTRUCTION
    message = build_rag_user_message(
        "What is an embedding?",
        [{"chunk_id": CHUNK, "title": "LLM notes", "text": "Embeddings are vectors."}],
    )
    assert f"[CHUNK:{CHUNK}]" in message
