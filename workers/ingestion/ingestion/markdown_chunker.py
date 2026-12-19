"""Deterministic Markdown heading chunker with SHA-256 content hashes.

Splits documents on ATX headings (``#`` through ``######``) outside fenced code
blocks. Each chunk records the file path, a 1-based inclusive line range, the
raw text for that range and a SHA-256 hash of its UTF-8 content. Identical input
always produces identical chunks, line ranges and hashes.

Parsed text is treated strictly as data; nothing in the document is executed or
evaluated.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from ingestion.errors import (
    EmptyDocumentError,
    InvalidEncodingError,
    OversizedDocumentError,
)

DEFAULT_MAX_BYTES = 1_000_000

# Up to three leading spaces, one to six '#', at least one space, then the title.
# Optional closing '#' sequence must be preceded by whitespace.
_HEADING_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
_FENCE_OPEN_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_FENCE_CLOSE_RE = re.compile(r"^ {0,3}(`{3,}|~{3,})[ \t]*$")


@dataclass(frozen=True)
class Chunk:
    """One deterministic chunk of a source document."""

    file_path: str
    start_line: int
    end_line: int
    content: str
    content_hash: str
    heading_path: tuple[str, ...] = ()


def _sha256(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _make_chunk(
    lines: list[str],
    start_line: int,
    end_line: int,
    heading_path: tuple[str, ...],
    file_path: str,
) -> Chunk | None:
    """Build a chunk from an inclusive line span, trimming outer blank lines."""
    while start_line <= end_line and not lines[start_line - 1].strip():
        start_line += 1
    while end_line >= start_line and not lines[end_line - 1].strip():
        end_line -= 1
    if start_line > end_line:
        return None
    content = "\n".join(lines[start_line - 1 : end_line])
    return Chunk(
        file_path=file_path,
        start_line=start_line,
        end_line=end_line,
        content=content,
        content_hash=_sha256(content),
        heading_path=heading_path,
    )


def _fence_opening(line: str) -> tuple[str, int] | None:
    match = _FENCE_OPEN_RE.match(line)
    if match is None:
        return None
    fence = match.group(1)
    if fence[0] == "`" and "`" in match.group(2):
        return None
    return fence[0], len(fence)


def _closes_fence(line: str, fence_char: str, fence_len: int) -> bool:
    match = _FENCE_CLOSE_RE.match(line)
    if match is None:
        return False
    fence = match.group(1)
    return fence[0] == fence_char and len(fence) >= fence_len


def chunk_markdown(
    text: str,
    *,
    file_path: str,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> list[Chunk]:
    """Split Markdown text into deterministic chunks.

    Raises typed ``IngestionError`` subclasses for empty, oversized or (via
    ``chunk_markdown_file``) non-UTF-8 input.

    Leading and trailing blank lines are excluded from each chunk, and the
    recorded ``start_line``/``end_line`` match the retained content exactly.
    """
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    if len(text.encode("utf-8")) > max_bytes:
        raise OversizedDocumentError(
            f"{file_path}: document exceeds the {max_bytes}-byte ingestion limit"
        )
    if not text.strip():
        raise EmptyDocumentError(f"{file_path}: document is empty")

    lines = text.splitlines()
    chunks: list[Chunk] = []
    heading_stack: list[tuple[int, str]] = []
    current_path: tuple[str, ...] = ()
    chunk_start = 1
    fence_char: str | None = None
    fence_len = 0

    def flush(end_line: int) -> None:
        chunk = _make_chunk(lines, chunk_start, end_line, current_path, file_path)
        if chunk is not None:
            chunks.append(chunk)

    for line_number, line in enumerate(lines, start=1):
        if fence_char is not None:
            if _closes_fence(line, fence_char, fence_len):
                fence_char = None
                fence_len = 0
            continue

        opening = _fence_opening(line)
        if opening is not None:
            fence_char, fence_len = opening
            continue

        heading = _HEADING_RE.match(line)
        if heading is None:
            continue

        flush(line_number - 1)
        level = len(heading.group(1))
        title = heading.group(2).strip()
        while heading_stack and heading_stack[-1][0] >= level:
            heading_stack.pop()
        heading_stack.append((level, title))
        current_path = tuple(entry[1] for entry in heading_stack)
        chunk_start = line_number

    flush(len(lines))
    return chunks


def chunk_markdown_file(
    file_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> list[Chunk]:
    """Read a UTF-8 Markdown file and chunk it deterministically."""
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    path = Path(file_path)
    raw = path.read_bytes()
    if len(raw) > max_bytes:
        raise OversizedDocumentError(
            f"{file_path}: document exceeds the {max_bytes}-byte ingestion limit"
        )
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidEncodingError(f"{file_path}: document is not valid UTF-8") from exc
    return chunk_markdown(text, file_path=str(file_path), max_bytes=max_bytes)
