import hashlib

import pytest

from ingestion import (
    Chunk,
    EmptyDocumentError,
    IngestionFailureReason,
    InvalidEncodingError,
    OversizedDocumentError,
    chunk_markdown,
    chunk_markdown_file,
)

SAMPLE = """Preamble line.

# Checkout
Intro.

## Retries
Retry twice.

# Inventory
Reservations last 15 minutes.
"""


def test_chunks_by_heading_with_line_ranges_and_paths() -> None:
    chunks = chunk_markdown(SAMPLE, file_path="docs/checkout.md")

    assert [(c.start_line, c.end_line, c.heading_path) for c in chunks] == [
        (1, 1, ()),
        (3, 4, ("Checkout",)),
        (6, 7, ("Checkout", "Retries")),
        (9, 10, ("Inventory",)),
    ]
    assert chunks[0].content == "Preamble line."
    assert chunks[1].content == "# Checkout\nIntro."
    assert chunks[2].content == "## Retries\nRetry twice."
    assert chunks[3].content == "# Inventory\nReservations last 15 minutes."
    assert all(c.file_path == "docs/checkout.md" for c in chunks)


def test_line_ranges_match_original_lines() -> None:
    lines = SAMPLE.splitlines()
    for chunk in chunk_markdown(SAMPLE, file_path="docs/checkout.md"):
        expected = "\n".join(lines[chunk.start_line - 1 : chunk.end_line])
        assert chunk.content == expected


def test_content_before_first_heading_is_its_own_chunk() -> None:
    chunks = chunk_markdown("\n\nLead paragraph.\n\n# Section\nBody.\n", file_path="a.md")
    assert [(c.start_line, c.end_line, c.heading_path) for c in chunks] == [
        (3, 3, ()),
        (5, 6, ("Section",)),
    ]
    assert chunks[0].content == "Lead paragraph."


def test_headings_inside_fenced_code_blocks_are_not_split() -> None:
    text = """# Handler

```python
# not a heading
## also not a heading
```

~~~text
# still not a heading
~~~

After fence.
"""
    chunks = chunk_markdown(text, file_path="docs/handler.md")
    assert len(chunks) == 1
    assert chunks[0].heading_path == ("Handler",)
    assert chunks[0].start_line == 1
    assert chunks[0].end_line == 12
    assert "# not a heading" in chunks[0].content
    assert "# still not a heading" in chunks[0].content


def test_fence_must_close_with_same_character_and_sufficient_length() -> None:
    text = """# One

````md
```
# still code
````

# Two
Body.
"""
    chunks = chunk_markdown(text, file_path="a.md")
    assert [c.heading_path for c in chunks] == [("One",), ("Two",)]
    assert "# still code" in chunks[0].content


def test_hierarchy_pops_when_heading_level_rises() -> None:
    text = "# A\n## B\n## C\n### D\n# E\n"
    chunks = chunk_markdown(text, file_path="a.md")
    assert [c.heading_path for c in chunks] == [
        ("A",),
        ("A", "B"),
        ("A", "C"),
        ("A", "C", "D"),
        ("E",),
    ]


def test_non_heading_hash_lines_and_closing_hashes() -> None:
    text = "#topic without space\n    # indented code\n## Title ##\nBody.\n"
    chunks = chunk_markdown(text, file_path="a.md")
    assert len(chunks) == 2
    assert chunks[0].heading_path == ()
    assert chunks[0].content == "#topic without space\n    # indented code"
    assert chunks[1].heading_path == ("Title",)
    assert chunks[1].content == "## Title ##\nBody."


def test_chunking_and_hashes_are_deterministic() -> None:
    first = chunk_markdown(SAMPLE, file_path="docs/checkout.md")
    second = chunk_markdown(SAMPLE, file_path="docs/checkout.md")
    assert first == second
    for chunk in first:
        assert chunk.content_hash == hashlib.sha256(chunk.content.encode("utf-8")).hexdigest()


def test_known_hash_is_stable() -> None:
    chunks = chunk_markdown("# Title\nBody.\n", file_path="a.md")
    assert chunks[0].content_hash == (
        "c189f6d0cf94562bffa0145aec89ec0123fbab5b9b76407dc379ff6eb5bba7a7"
    )


def test_chunk_is_frozen_dataclass() -> None:
    chunk = chunk_markdown("# A\nB\n", file_path="a.md")[0]
    assert isinstance(chunk, Chunk)
    with pytest.raises(AttributeError):
        chunk.content = "mutated"  # type: ignore[misc]


@pytest.mark.parametrize("text", ["", "   \n\t\n"])
def test_empty_documents_fail_cleanly(text: str) -> None:
    with pytest.raises(EmptyDocumentError) as exc_info:
        chunk_markdown(text, file_path="empty.md")
    assert exc_info.value.reason is IngestionFailureReason.EMPTY_DOCUMENT
    assert "empty.md" in str(exc_info.value)


def test_empty_file_fails_cleanly(tmp_path) -> None:
    path = tmp_path / "empty.md"
    path.write_bytes(b"")
    with pytest.raises(EmptyDocumentError):
        chunk_markdown_file(path)


def test_non_utf8_file_fails_cleanly(tmp_path) -> None:
    path = tmp_path / "binary.md"
    path.write_bytes(b"# Title\n\xff\xfe\x00")
    with pytest.raises(InvalidEncodingError) as exc_info:
        chunk_markdown_file(path)
    assert exc_info.value.reason is IngestionFailureReason.INVALID_ENCODING
    assert "UTF-8" in str(exc_info.value)


def test_oversized_text_fails_cleanly() -> None:
    with pytest.raises(OversizedDocumentError) as exc_info:
        chunk_markdown("# A\n" + "x" * 100, file_path="big.md", max_bytes=20)
    assert exc_info.value.reason is IngestionFailureReason.OVERSIZED_DOCUMENT
    assert "20-byte" in str(exc_info.value)


def test_oversized_file_fails_before_decoding(tmp_path) -> None:
    path = tmp_path / "big.md"
    path.write_bytes(b"\xff" * 30)
    with pytest.raises(OversizedDocumentError):
        chunk_markdown_file(path, max_bytes=10)


def test_file_chunking_records_path_ranges_and_hashes(tmp_path) -> None:
    path = tmp_path / "guide.md"
    path.write_text(SAMPLE, encoding="utf-8")
    chunks = chunk_markdown_file(path)
    assert len(chunks) == 4
    assert all(c.file_path == str(path) for c in chunks)
    assert chunks[2].start_line == 6
    assert chunks[2].end_line == 7
    assert chunks[2].content_hash == hashlib.sha256(chunks[2].content.encode()).hexdigest()


def test_max_bytes_must_be_positive() -> None:
    with pytest.raises(ValueError):
        chunk_markdown("# A\n", file_path="a.md", max_bytes=0)
