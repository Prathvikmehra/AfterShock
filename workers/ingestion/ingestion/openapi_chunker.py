"""Deterministic OpenAPI 3 chunker.

Emits one chunk per operation (``paths.<path>.<method>``) and one per component
schema (``components.schemas.<name>``), in document order. Dependencies that an
operation lists under ``x-service-dependencies`` become relationships.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import yaml

from ingestion.markdown_chunker import DEFAULT_MAX_BYTES, Chunk
from ingestion.structured import (
    Document,
    Entry,
    Relationship,
    RelationshipOrigin,
    StructuredDocument,
    read_text,
    scalar_text,
)

HTTP_METHODS = frozenset({"get", "put", "post", "delete", "options", "head", "patch", "trace"})
DEPENDENCIES_KEY = "x-service-dependencies"


def chunk_openapi(
    text: str,
    *,
    file_path: str,
    service: str,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> StructuredDocument:
    """Split an OpenAPI document into chunks and read its service dependencies.

    ``service`` is the service that the specification describes. The document does
    not state it reliably, so the caller has to.

    Raises typed ``IngestionError`` subclasses for empty, oversized or malformed input.
    """
    if not service.strip():
        raise ValueError("service must not be empty")
    document = Document(text, file_path=file_path, max_bytes=max_bytes)
    top = {entry.key: entry for entry in document.entries(document.root)}
    version = scalar_text(top["openapi"].value) if "openapi" in top else None
    if version is None or not version.startswith("3."):
        raise document.malformed("not an OpenAPI 3 document")

    chunks: list[Chunk] = []
    relationships: list[Relationship] = []
    for section in top.values():
        if section.key == "paths":
            for path in document.entries(section.value, section.end_line):
                for operation in document.entries(path.value, path.end_line):
                    if operation.key not in HTTP_METHODS:
                        continue
                    chunk = document.chunk(operation, ("paths", path.key, operation.key))
                    chunks.append(chunk)
                    relationships.extend(_dependencies(document, operation, chunk, service))
        elif section.key == "components":
            for component in document.entries(section.value, section.end_line):
                if component.key != "schemas":
                    continue
                for schema in document.entries(component.value, component.end_line):
                    path_to_schema = ("components", "schemas", schema.key)
                    chunks.append(document.chunk(schema, path_to_schema))
    return StructuredDocument(tuple(chunks), tuple(relationships))


def _dependencies(
    document: Document, operation: Entry, chunk: Chunk, service: str
) -> Iterator[Relationship]:
    for extension in document.entries(operation.value, operation.end_line):
        if extension.key != DEPENDENCIES_KEY:
            continue
        if not isinstance(extension.value, yaml.SequenceNode):
            raise document.malformed(f"{DEPENDENCIES_KEY} must be a list", extension.value)
        for item in extension.value.value:
            fields = {entry.key: entry.value for entry in document.entries(item)}
            target = scalar_text(fields.get("service"))
            if target is None:
                raise document.malformed(f"{DEPENDENCIES_KEY} needs a service name", item)
            if target == service:
                continue
            # The origin says where we found the link. A document cannot choose it.
            yield Relationship(
                from_service=service,
                to_service=target,
                origin=RelationshipOrigin.SPECIFICATION,
                evidence=chunk,
                reason=scalar_text(fields.get("reason")),
            )


def chunk_openapi_file(
    file_path: str | Path,
    *,
    service: str,
    max_bytes: int = DEFAULT_MAX_BYTES,
) -> StructuredDocument:
    """Read a UTF-8 OpenAPI file and chunk it deterministically."""
    text = read_text(file_path, max_bytes)
    return chunk_openapi(text, file_path=str(file_path), service=service, max_bytes=max_bytes)
