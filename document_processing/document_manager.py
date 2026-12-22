"""Unified document upload validation, safe storage, duplicate check, and extraction."""

from datetime import datetime, timezone
import hashlib
import logging
from pathlib import Path
import re
from typing import Iterable
import uuid

from config.settings import Settings, get_settings
from document_processing.docx_processor import extract_docx_segments
from document_processing.exceptions import (
    DocumentProcessingError,
    DuplicateDocumentError,
    FileSizeError,
    UnsupportedFileTypeError,
)
from document_processing.models import (
    BatchUploadResult,
    ExtractedDocument,
    FailedUpload,
)
from document_processing.pdf_processor import extract_pdf_segments
from document_processing.txt_processor import extract_txt_segments

logger = logging.getLogger(__name__)

_EXTRACTOR_BY_EXTENSION = {
    ".pdf": extract_pdf_segments,
    ".docx": extract_docx_segments,
    ".txt": extract_txt_segments,
}


def sanitize_filename(filename: str) -> str:
    """Return a safe basename free of directory traversal or unsafe characters."""
    basename = Path(filename.replace("\\", "/")).name.strip()
    if not basename or basename in {".", ".."}:
        raise UnsupportedFileTypeError("Uploaded filename is empty or invalid.")
    sanitized = re.sub(r"[^A-Za-z0-9._ -]", "_", basename)
    return sanitized


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hex digest for content-based duplicate detection."""
    return hashlib.sha256(data).hexdigest()


class DocumentManager:
    """Validates, stores, deduplicates, and extracts text from uploaded documents."""

    def __init__(
        self,
        settings: Settings | None = None,
        known_hashes: Iterable[str] | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_directories()
        self._known_hashes: set[str] = set(known_hashes or ())

    @property
    def known_hashes(self) -> frozenset[str]:
        """Return immutable view of known document SHA-256 hashes."""
        return frozenset(self._known_hashes)

    def register_hash(self, file_hash: str) -> None:
        """Record an existing document hash to prevent duplicate uploads."""
        self._known_hashes.add(file_hash)

    def unregister_hash(self, file_hash: str) -> None:
        """Remove a document hash (e.g., when a document is deleted)."""
        self._known_hashes.discard(file_hash)

    def validate_upload(self, filename: str, data: bytes) -> tuple[str, str]:
        """Validate filename extension and file size.

        Returns:
            Tuple of (sanitized_filename, normalized_extension).
        """
        safe_name = sanitize_filename(filename)
        extension = Path(safe_name).suffix.lower()
        if extension not in self.settings.allowed_extensions:
            allowed = ", ".join(self.settings.allowed_extensions)
            raise UnsupportedFileTypeError(
                f"Unsupported file type '{extension or 'none'}' for '{safe_name}'. "
                f"Allowed formats: {allowed}."
            )

        size_bytes = len(data)
        if size_bytes == 0:
            raise FileSizeError(f"File '{safe_name}' is empty (0 bytes).")
        if size_bytes > self.settings.max_file_size_bytes:
            raise FileSizeError(
                f"File '{safe_name}' exceeds maximum allowed size of "
                f"{self.settings.max_file_size_mb} MB."
            )

        return safe_name, extension

    def process_bytes(self, filename: str, data: bytes) -> ExtractedDocument:
        """Validate, store, deduplicate, and extract text from raw uploaded bytes."""
        safe_name, extension = self.validate_upload(filename, data)
        file_hash = compute_sha256(data)

        if file_hash in self._known_hashes:
            raise DuplicateDocumentError(
                f"Document '{safe_name}' has already been uploaded (duplicate content detected)."
            )

        document_id = str(uuid.uuid4())
        upload_timestamp = datetime.now(timezone.utc).isoformat()
        stored_path = self.settings.uploads_dir / f"{document_id}_{safe_name}"

        try:
            stored_path.write_bytes(data)
            extractor = _EXTRACTOR_BY_EXTENSION[extension]
            segments = extractor(
                file_path=stored_path,
                document_id=document_id,
                original_filename=safe_name,
                upload_timestamp=upload_timestamp,
            )
        except Exception:
            # Clean up temporary/stored file if extraction fails so disk stays clean.
            if stored_path.exists():
                stored_path.unlink(missing_ok=True)
            raise

        self._known_hashes.add(file_hash)
        logger.info(
            "Extracted document '%s' (id=%s, type=%s, segments=%d)",
            safe_name,
            document_id,
            extension.lstrip("."),
            len(segments),
        )

        return ExtractedDocument(
            document_id=document_id,
            filename=safe_name,
            file_type=extension.lstrip("."),
            file_hash=file_hash,
            file_size_bytes=len(data),
            upload_timestamp=upload_timestamp,
            stored_path=str(stored_path),
            segments=segments,
        )

    def process_file(self, file_path: Path | str) -> ExtractedDocument:
        """Validate and extract an existing local file on disk."""
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"File not found: {path}")
        return self.process_bytes(path.name, path.read_bytes())

    def process_multiple(
        self,
        files: Iterable[tuple[str, bytes]],
    ) -> BatchUploadResult:
        """Process multiple (filename, bytes) uploads and categorize outcomes."""
        result = BatchUploadResult()
        for filename, data in files:
            try:
                extracted = self.process_bytes(filename, data)
                result.succeeded.append(extracted)
            except DuplicateDocumentError as exc:
                result.duplicates.append(
                    FailedUpload(
                        filename=filename,
                        reason=str(exc),
                        error_type=type(exc).__name__,
                    )
                )
            except DocumentProcessingError as exc:
                result.failed.append(
                    FailedUpload(
                        filename=filename,
                        reason=str(exc),
                        error_type=type(exc).__name__,
                    )
                )
        return result
