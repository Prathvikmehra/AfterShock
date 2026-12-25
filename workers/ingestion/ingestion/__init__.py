"""AFTERSHOCK ingestion building blocks."""

from ingestion.config_chunker import chunk_config, chunk_config_file
from ingestion.errors import (
    EmptyDocumentError,
    IngestionError,
    IngestionFailureReason,
    InvalidEncodingError,
    MalformedDocumentError,
    OversizedDocumentError,
)
from ingestion.markdown_chunker import (
    DEFAULT_MAX_BYTES,
    Chunk,
    chunk_markdown,
    chunk_markdown_file,
)
from ingestion.openapi_chunker import chunk_openapi, chunk_openapi_file
from ingestion.structured import Relationship, RelationshipOrigin, StructuredDocument

__all__ = [
    "DEFAULT_MAX_BYTES",
    "Chunk",
    "EmptyDocumentError",
    "IngestionError",
    "IngestionFailureReason",
    "InvalidEncodingError",
    "MalformedDocumentError",
    "OversizedDocumentError",
    "Relationship",
    "RelationshipOrigin",
    "StructuredDocument",
    "chunk_config",
    "chunk_config_file",
    "chunk_markdown",
    "chunk_markdown_file",
    "chunk_openapi",
    "chunk_openapi_file",
]
