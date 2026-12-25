"""Shared reader for YAML and JSON documents that keeps line numbers.

Documents are only parsed into a syntax tree. No values or objects are built from
them, so tags such as ``!!python/object`` have no effect, and aliases are never
expanded.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import yaml

from ingestion.errors import (
    EmptyDocumentError,
    InvalidEncodingError,
    MalformedDocumentError,
    OversizedDocumentError,
)
from ingestion.markdown_chunker import Chunk

# Lines that can follow a section without belonging to it.
_FILLER_RE = re.compile(r"\s*(?:#.*)?|\.\.\.\s*")
_MERGE_TAG = "tag:yaml.org,2002:merge"


class RelationshipOrigin(StrEnum):
    """Where a service relationship was found (see docs/evidence-ledger.md)."""

    SPECIFICATION = "specification"
    CONFIGURATION = "configuration"


@dataclass(frozen=True)
class Relationship:
    """A documented dependency between two services, with the chunk that states it."""

    from_service: str
    to_service: str
    origin: RelationshipOrigin
    evidence: Chunk
    reason: str | None = None


@dataclass(frozen=True)
class StructuredDocument:
    """Everything extracted from one OpenAPI or configuration file."""

    chunks: tuple[Chunk, ...]
    relationships: tuple[Relationship, ...]


@dataclass(frozen=True)
class Entry:
    """One ``key: value`` pair with its 1-based inclusive line range."""

    key: str
    value: yaml.Node
    start_line: int
    end_line: int


def read_text(file_path: str | Path, max_bytes: int) -> str:
    """Read a UTF-8 file, checking the size before decoding."""
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive")
    raw = Path(file_path).read_bytes()
    if len(raw) > max_bytes:
        raise OversizedDocumentError(
            f"{file_path}: document exceeds the {max_bytes}-byte ingestion limit"
        )
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidEncodingError(f"{file_path}: document is not valid UTF-8") from exc


class Document:
    """A parsed YAML or JSON file whose top level is a mapping."""

    def __init__(self, text: str, *, file_path: str, max_bytes: int) -> None:
        if max_bytes <= 0:
            raise ValueError("max_bytes must be positive")
        if len(text.encode("utf-8")) > max_bytes:
            raise OversizedDocumentError(
                f"{file_path}: document exceeds the {max_bytes}-byte ingestion limit"
            )
        if not text.strip():
            raise EmptyDocumentError(f"{file_path}: document is empty")
        self.file_path = file_path
        self.lines = text.splitlines()
        root = self._parse(text)
        if root is None:
            raise EmptyDocumentError(f"{file_path}: document is empty")
        if not isinstance(root, yaml.MappingNode):
            raise self.malformed("the top level must be a mapping", root)
        self.root = root

    def malformed(self, problem: str, node: yaml.Node | None = None) -> MalformedDocumentError:
        """Build an error that names the file and, when known, the line."""
        where = "" if node is None else f":{node.start_mark.line + 1}"
        return MalformedDocumentError(f"{self.file_path}{where}: {problem}")

    def _parse(self, text: str) -> yaml.Node | None:
        try:
            if self.file_path.lower().endswith(".json"):
                json.loads(text)
                # Valid JSON has tabs only between tokens, where YAML does not allow them.
                text = text.replace("\t", " ")
            return yaml.compose(text, Loader=yaml.SafeLoader)
        except json.JSONDecodeError as exc:
            raise MalformedDocumentError(
                f"{self.file_path}:{exc.lineno}: invalid JSON: {exc.msg}"
            ) from exc
        except yaml.MarkedYAMLError as exc:
            line = "" if exc.problem_mark is None else f":{exc.problem_mark.line + 1}"
            raise MalformedDocumentError(
                f"{self.file_path}{line}: invalid YAML: {exc.problem}"
            ) from exc
        except yaml.YAMLError as exc:
            raise MalformedDocumentError(f"{self.file_path}: invalid YAML") from exc
        except RecursionError as exc:
            raise MalformedDocumentError(f"{self.file_path}: nested too deeply") from exc

    def entries(self, node: yaml.Node | None, last_line: int | None = None) -> Iterator[Entry]:
        """Yield the pairs of a mapping. Anything that is not a mapping has none.

        ``last_line`` is where the mapping itself ends, by default the end of the file.
        """
        if not isinstance(node, yaml.MappingNode):
            return
        last_line = len(self.lines) if last_line is None else last_line
        seen: set[str] = set()
        for index, (key, value) in enumerate(node.value):
            if not isinstance(key, yaml.ScalarNode):
                raise self.malformed("a mapping key must be a plain value", key)
            if key.value in seen:
                raise self.malformed(f"duplicate key {key.value!r}", key)
            seen.add(key.value)
            if key.tag == _MERGE_TAG:
                continue
            end_line = _last_line(key, value)
            if not node.flow_style:
                is_last = index + 1 == len(node.value)
                limit = last_line if is_last else node.value[index + 1][0].start_mark.line
                # Keep what the tree does not locate, such as a closing "- *alias".
                while limit > end_line and _FILLER_RE.fullmatch(self.lines[limit - 1]):
                    limit -= 1
                end_line = max(end_line, limit)
            # A block scalar can end in blank lines that are not worth citing.
            while not self.lines[end_line - 1].strip():
                end_line -= 1
            yield Entry(key.value, value, key.start_mark.line + 1, end_line)

    def chunk(self, entry: Entry, path: tuple[str, ...]) -> Chunk:
        """Build the chunk for the lines of an entry."""
        content = "\n".join(self.lines[entry.start_line - 1 : entry.end_line])
        return Chunk(
            file_path=self.file_path,
            start_line=entry.start_line,
            end_line=entry.end_line,
            content=content,
            content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            heading_path=path,
        )


def _last_line(key: yaml.Node, value: yaml.Node) -> int:
    """The 1-based line on which a ``key: value`` pair ends, as far as the tree tells."""
    line = key.end_mark.line + 1
    parent_start = key.start_mark.index
    # An alias is the node it refers to, so it starts before its parent or is the parent.
    while value.start_mark.index > parent_start:
        if isinstance(value, yaml.ScalarNode):
            if not value.value and value.style is None:
                # The parser places a missing value, or one with only a tag, at the next token.
                missing = value.start_mark.index == value.end_mark.index
                return line if missing else max(line, value.start_mark.line + 1)
            # A block scalar ends at the start of the line behind it.
            ends_before = value.style in ("|", ">") and value.end_mark.column == 0
            return max(line, value.end_mark.line + (0 if ends_before else 1))
        if value.flow_style or not value.value:
            return max(line, value.end_mark.line + 1)
        parent_start = value.start_mark.index
        last = value.value[-1]
        if isinstance(value, yaml.MappingNode):
            # Only scalars have an exact end, a key can be a block collection.
            mark = last[0].end_mark if isinstance(last[0], yaml.ScalarNode) else last[0].start_mark
            line = max(line, mark.line + 1)
            value = last[1]
        else:
            value = last
    return line


def scalar_text(node: yaml.Node | None) -> str | None:
    """The text of a non-empty scalar, otherwise None."""
    if isinstance(node, yaml.ScalarNode) and node.value.strip():
        return node.value.strip()
    return None
