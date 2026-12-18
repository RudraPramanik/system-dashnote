"""Tests for FileParsingEngine text extraction."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from shared.utils.parsers import MAX_CHARS, FileParsingEngine


def test_extract_text_plain():
    result = FileParsingEngine.extract_text(b"Hello world plain text", "text/plain")
    assert result == "Hello world plain text"


def test_extract_text_html_strips_scripts():
    html = b"<html><body><p>Hello</p><script>bad()</script></body></html>"
    result = FileParsingEngine.extract_text(html, "text/html")
    assert "Hello" in result
    assert "bad()" not in result


def test_extract_text_empty_bytes():
    assert FileParsingEngine.extract_text(b"", "text/plain") == ""


def test_extract_text_unsupported_mime():
    assert FileParsingEngine.extract_text(b"\x00\x01\x02", "application/octet-stream") == ""


def test_extract_text_markdown():
    content = b"# Title\n\nSome markdown content."
    result = FileParsingEngine.extract_text(content, "text/markdown")
    assert "Title" in result
    assert "markdown content" in result


def test_extract_text_truncates_at_max_chars():
    content = b"x" * (MAX_CHARS + 1000)
    result = FileParsingEngine.extract_text(content, "text/plain")
    assert len(result) == MAX_CHARS


def test_extract_text_utf8_sig():
    content = "\ufeffHello".encode("utf-8-sig")
    result = FileParsingEngine.extract_text(content, "text/plain")
    assert "Hello" in result


def test_messy_unsupported_fixture():
    fixture = Path(__file__).resolve().parent / "fixtures" / "messy_unsupported.bin"
    raw = fixture.read_bytes()
    assert FileParsingEngine.extract_text(raw, "application/octet-stream") == ""


def test_messy_empty_pdf_fixture_does_not_raise():
    fixture = Path(__file__).resolve().parent / "fixtures" / "messy_empty_pdf.pdf"
    raw = fixture.read_bytes()
    # Degenerate PDF: empty string or short text — must not raise into the worker.
    result = FileParsingEngine.extract_text(raw, "application/pdf")
    assert isinstance(result, str)


def test_extract_pdf_blank_page_maps_to_no_text():
    import io

    import pypdf

    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=72, height=72)
    buffer = io.BytesIO()
    writer.write(buffer)
    assert FileParsingEngine.extract_pdf(buffer.getvalue(), max_pages=5).strip() == ""


def test_extract_pdf_stops_at_page_budget(monkeypatch):
    calls: list[int] = []

    class _Page:
        def __init__(self, number: int) -> None:
            self.number = number

        def extract_text(self) -> str:
            calls.append(self.number)
            return f"page-{self.number}"

    class _Reader:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            self.pages = [_Page(1), _Page(2), _Page(3)]

    import pypdf

    monkeypatch.setattr(pypdf, "PdfReader", _Reader)
    text = FileParsingEngine.extract_pdf(b"%PDF-test", max_pages=1)
    assert calls == [1]
    assert "page-1" in text
    assert "page-2" not in text


@pytest.mark.asyncio
async def test_bounded_extract_kills_hung_worker_then_completes_next():
    from shared.contracts.file_indexing import PARSE_TIMEOUT
    from shared.utils.pdf_extract import (
        block_for_test,
        echo_utf8,
        run_bounded_extract,
    )

    text, error = await run_bounded_extract(
        b"stuck",
        timeout_s=0.4,
        max_pages=1,
        worker=block_for_test,
    )
    assert text == ""
    assert error == PARSE_TIMEOUT

    text, error = await run_bounded_extract(
        b"hello",
        timeout_s=20,
        max_pages=1,
        worker=echo_utf8,
    )
    assert error is None
    assert text == "hello"
