"""
Killable PDF text extraction.

pypdf runs in a one-shot child process. The parent kills that process when
the deadline passes, so a stuck page cannot occupy a worker thread.
"""
from __future__ import annotations

import asyncio
import multiprocessing
import os
import time
from collections.abc import Callable
from multiprocessing.connection import Connection

from shared.contracts.file_indexing import PARSE_FAILED, PARSE_TIMEOUT

PdfWorker = Callable[[bytes, int], str]


def _src_dir() -> str:
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _ensure_src_on_pythonpath() -> None:
    """Spawned children do not inherit a runtime sys.path insert."""
    src = _src_dir()
    current = os.environ.get("PYTHONPATH", "")
    parts = [part for part in current.split(os.pathsep) if part]
    if src not in parts:
        os.environ["PYTHONPATH"] = src if not current else src + os.pathsep + current


def pdf_worker(content: bytes, max_pages: int) -> str:
    """Child entry: extract text or raise. Empty string means no text layer."""
    from shared.utils.parsers import FileParsingEngine

    return FileParsingEngine.extract_pdf(content, max_pages=max_pages)


def block_for_test(content: bytes, max_pages: int) -> str:
    """Test double that does not return before a short deadline."""
    del content, max_pages
    time.sleep(30)
    return "late"


def echo_utf8(content: bytes, max_pages: int) -> str:
    """Test double that returns the payload as text."""
    del max_pages
    return content.decode("utf-8")


def _child_entry(
    conn: Connection,
    worker: PdfWorker,
    content: bytes,
    max_pages: int,
) -> None:
    try:
        text = worker(content, max_pages)
        conn.send(("ok", text if isinstance(text, str) else ""))
    except Exception as exc:
        conn.send(("err", str(exc)[:200]))
    finally:
        conn.close()


async def run_bounded_extract(
    content: bytes,
    *,
    timeout_s: float,
    max_pages: int,
    worker: PdfWorker = pdf_worker,
) -> tuple[str, str | None]:
    """
    Run worker(content, max_pages) in a child process.

    Returns (text, None) on success, including an empty text layer.
    Returns ("", parse_timeout) when the child is killed at the deadline.
    Returns ("", parse_failed) when the child errors or exits without a result.
    """
    _ensure_src_on_pythonpath()
    ctx = multiprocessing.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    proc = ctx.Process(
        target=_child_entry,
        args=(child_conn, worker, content, max_pages),
    )
    proc.start()
    child_conn.close()
    deadline = time.monotonic() + timeout_s
    try:
        while True:
            if parent_conn.poll(0):
                break
            if not proc.is_alive():
                break
            if time.monotonic() >= deadline:
                proc.kill()
                proc.join(5)
                return "", PARSE_TIMEOUT
            await asyncio.sleep(0.05)
        proc.join(2)
        if not parent_conn.poll(1):
            return "", PARSE_FAILED
        kind, payload = parent_conn.recv()
    finally:
        if proc.is_alive():
            proc.kill()
            proc.join(5)
        parent_conn.close()

    if kind != "ok":
        return "", PARSE_FAILED
    return payload or "", None


async def extract_pdf_bounded(content: bytes) -> tuple[str, str | None]:
    """Production PDF extract using settings for the page budget and deadline."""
    from config import get_settings

    settings = get_settings()
    return await run_bounded_extract(
        content,
        timeout_s=float(settings.PDF_PARSE_TIMEOUT_SECONDS),
        max_pages=int(settings.PDF_MAX_PAGES),
        worker=pdf_worker,
    )
