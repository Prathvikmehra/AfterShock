"""Deterministic chunker for YAML and JSON configuration files.

Emits one chunk per service under a top-level ``services`` mapping and one for
every other top-level section, in document order. A service section that names
another service gives a relationship.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import yaml

from ingestion.markdown_chunker import DEFAULT_MAX_BYTES, Chunk
from ingestion.structured import (
    Document,
    Relationship,
    RelationshipOrigin,
    StructuredDocument,
    read_text,
    scalar_text,
)

SERVICES_KEY = "services"
DEPENDS_ON_KEY = "depends_on"


def chunk_config(
    text: str,
    *,
    file_path: str,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> StructuredDocument:
    """Split a configuration document into chunks and read its service links.

    Raises typed ``IngestionError`` subclasses for empty, oversized or malformed input.
    """
    document = Document(text, file_path=file_path, max_bytes=max_bytes)
    chunks: list[Chunk] = []
    relationships: list[Relationship] = []
    for section in document.entries(document.root):
        services = []
        if section.key == SERVICES_KEY:
            services = list(document.entries(section.value, section.end_line))
        if not services:
            chunks.append(document.chunk(section, (section.key,)))
            continue
        known = {service.key for service in services}
        for service in services:
            chunk = document.chunk(service, (SERVICES_KEY, service.key))
            chunks.append(chunk)
            # dict.fromkeys removes repeated names and keeps their order.
            for target in dict.fromkeys(_named_services(document, service.value, known)):
                if target != service.key:
                    relationships.append(
                        Relationship(
                            from_service=service.key,
                            to_service=target,
                            origin=RelationshipOrigin.CONFIGURATION,
                            evidence=chunk,
                        )
                    )
    return StructuredDocument(tuple(chunks), tuple(relationships))


def _named_services(document: Document, node: yaml.Node, known: set[str]) -> Iterator[str]:
    """Services that a section names: in ``depends_on``, or as a value that is a known service."""
    for entry in document.entries(node):
        if entry.key == DEPENDS_ON_KEY:
            yield from _depends_on(document, entry.value)
    pending = [node]
    visited: set[int] = set()
    while pending:
        current = pending.pop()
        # Aliases can share a node or point back to a parent.
        if id(current) in visited:
            continue
        visited.add(id(current))
        if isinstance(current, yaml.ScalarNode):
            if current.value in known:
                yield current.value
        elif isinstance(current, yaml.MappingNode):
            pending.extend(value for _, value in reversed(current.value))
        else:
            pending.extend(reversed(current.value))


def _depends_on(document: Document, node: yaml.Node) -> Iterator[str]:
    """Names in ``depends_on``, which is one name, a list or a mapping as in Docker Compose."""
    if isinstance(node, yaml.MappingNode):
        yield from (entry.key for entry in document.entries(node))
        return
    for item in node.value if isinstance(node, yaml.SequenceNode) else [node]:
        name = scalar_text(item)
        if name is None:
            raise document.malformed(f"{DEPENDS_ON_KEY} needs service names", item)
        yield name


def chunk_config_file(
    file_path: str | Path,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> StructuredDocument:
    """Read a UTF-8 configuration file and chunk it deterministically."""
    text = read_text(file_path, max_bytes)
    return chunk_config(text, file_path=str(file_path), max_bytes=max_bytes)
