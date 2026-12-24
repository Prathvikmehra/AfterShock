"""Typed ingestion failures with stable reasons."""

from enum import StrEnum


class IngestionFailureReason(StrEnum):
    EMPTY_DOCUMENT = "empty_document"
    INVALID_ENCODING = "invalid_encoding"
    OVERSIZED_DOCUMENT = "oversized_document"
    MALFORMED_DOCUMENT = "malformed_document"


class IngestionError(ValueError):
    """Base error for a document that cannot be ingested."""

    reason: IngestionFailureReason

    def __init__(self, message: str) -> None:
        super().__init__(message)


class EmptyDocumentError(IngestionError):
    reason = IngestionFailureReason.EMPTY_DOCUMENT


class InvalidEncodingError(IngestionError):
    reason = IngestionFailureReason.INVALID_ENCODING


class OversizedDocumentError(IngestionError):
    reason = IngestionFailureReason.OVERSIZED_DOCUMENT


class MalformedDocumentError(IngestionError):
    reason = IngestionFailureReason.MALFORMED_DOCUMENT
