"""AFTERSHOCK ingestion building blocks."""

from ingestion.errors import (
    EmptyDocumentError,
    IngestionError,
    IngestionFailureReason,
    InvalidEncodingError,
    OversizedDocumentError,
)
from ingestion.markdown_chunker import (
    DEFAULT_MAX_BYTES,
    Chunk,
    chunk_markdown,
    chunk_markdown_file,
)

__all__ = [
    "DEFAULT_MAX_BYTES",
    "Chunk",
    "EmptyDocumentError",
    "IngestionError",
    "IngestionFailureReason",
    "InvalidEncodingError",
    "OversizedDocumentError",
    "chunk_markdown",
    "chunk_markdown_file",
]
