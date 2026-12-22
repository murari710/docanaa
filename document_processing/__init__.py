"""Document processing package for validating, extracting, cleaning, and chunking files."""

from document_processing.chunker import DocumentChunk, DocumentChunker
from document_processing.document_manager import DocumentManager, compute_sha256, sanitize_filename
from document_processing.exceptions import (
    DocumentExtractionError,
    DocumentProcessingError,
    DuplicateDocumentError,
    EmptyDocumentError,
    EncryptedDocumentError,
    FileSizeError,
    UnsupportedFileTypeError,
)
from document_processing.models import (
    BatchUploadResult,
    DocumentSegment,
    ExtractedDocument,
    FailedUpload,
)
from document_processing.text_cleaner import clean_text

__all__ = [
    "BatchUploadResult",
    "DocumentChunk",
    "DocumentChunker",
    "DocumentExtractionError",
    "DocumentManager",
    "DocumentProcessingError",
    "DocumentSegment",
    "DuplicateDocumentError",
    "EmptyDocumentError",
    "EncryptedDocumentError",
    "ExtractedDocument",
    "FailedUpload",
    "FileSizeError",
    "UnsupportedFileTypeError",
    "clean_text",
    "compute_sha256",
    "sanitize_filename",
]
