"""Custom exceptions for document validation and text extraction."""


class DocumentProcessingError(Exception):
    """Base exception for all document upload and extraction errors."""


class UnsupportedFileTypeError(DocumentProcessingError):
    """Raised when an uploaded file has an unsupported extension."""


class FileSizeError(DocumentProcessingError):
    """Raised when an uploaded file is empty (0 bytes) or exceeds the size limit."""


class EmptyDocumentError(DocumentProcessingError):
    """Raised when a document contains no extractable text."""


class EncryptedDocumentError(DocumentProcessingError):
    """Raised when a document is password-protected or encrypted."""


class DocumentExtractionError(DocumentProcessingError):
    """Raised when a document is corrupted or cannot be parsed."""


class DuplicateDocumentError(DocumentProcessingError):
    """Raised when an identical document (matching content hash) was already uploaded."""
