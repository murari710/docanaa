"""Data models for extracted document segments, metadata, and upload results."""

from dataclasses import dataclass, field


@dataclass(frozen=True)
class DocumentSegment:
    """Represents a single extracted unit (e.g., a PDF page or a DOCX/TXT body)."""

    document_id: str
    filename: str
    file_type: str
    upload_timestamp: str
    content: str
    page_number: int | None = None
    location: str = "Document"

    def to_metadata(self) -> dict[str, str | int]:
        """Return metadata dictionary safe for chunking and vector storage."""
        metadata: dict[str, str | int] = {
            "document_id": self.document_id,
            "filename": self.filename,
            "file_type": self.file_type,
            "upload_timestamp": self.upload_timestamp,
            "location": self.location,
        }
        if self.page_number is not None:
            metadata["page_number"] = self.page_number
        return metadata


@dataclass(frozen=True)
class ExtractedDocument:
    """Represents a validated, extracted document and all of its segments."""

    document_id: str
    filename: str
    file_type: str
    file_hash: str
    file_size_bytes: int
    upload_timestamp: str
    stored_path: str
    segments: tuple[DocumentSegment, ...]

    @property
    def total_pages(self) -> int | None:
        """Return page count for paginated documents, or None for single-stream files."""
        page_numbers = [seg.page_number for seg in self.segments if seg.page_number is not None]
        return len(page_numbers) if page_numbers else None

    @property
    def total_characters(self) -> int:
        """Total extracted character count across all segments."""
        return sum(len(seg.content) for seg in self.segments)


@dataclass(frozen=True)
class FailedUpload:
    """Represents a single failed or rejected file in a multi-file upload batch."""

    filename: str
    reason: str
    error_type: str


@dataclass(frozen=True)
class BatchUploadResult:
    """Structured result for multi-document upload and extraction."""

    succeeded: list[ExtractedDocument] = field(default_factory=list)
    duplicates: list[FailedUpload] = field(default_factory=list)
    failed: list[FailedUpload] = field(default_factory=list)
