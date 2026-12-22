"""Document chunking using LangChain RecursiveCharacterTextSplitter."""

from dataclasses import dataclass
from typing import Iterable

from langchain_text_splitters import RecursiveCharacterTextSplitter

from config.settings import Settings, get_settings
from document_processing.models import DocumentSegment, ExtractedDocument
from document_processing.text_cleaner import clean_text


@dataclass(frozen=True)
class DocumentChunk:
    """Represents a cleaned text chunk with full source traceability."""

    chunk_id: str
    document_id: str
    filename: str
    file_type: str
    upload_timestamp: str
    content: str
    chunk_index: int
    location: str
    page_number: int | None = None

    def to_metadata(self) -> dict[str, str | int]:
        """Return Chroma-compatible flat metadata dictionary."""
        metadata: dict[str, str | int] = {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "filename": self.filename,
            "file_type": self.file_type,
            "upload_timestamp": self.upload_timestamp,
            "chunk_index": self.chunk_index,
            "location": self.location,
        }
        if self.page_number is not None:
            metadata["page_number"] = self.page_number
        return metadata


class DocumentChunker:
    """Splits cleaned document segments into overlapping chunks with metadata."""

    def __init__(
        self,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
        settings: Settings | None = None,
    ) -> None:
        cfg = settings or get_settings()
        self.chunk_size = chunk_size if chunk_size is not None else cfg.chunk_size
        self.chunk_overlap = chunk_overlap if chunk_overlap is not None else cfg.chunk_overlap

        if self.chunk_size <= 0:
            raise ValueError(f"chunk_size must be positive, got {self.chunk_size}.")
        if self.chunk_overlap < 0 or self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"chunk_overlap ({self.chunk_overlap}) must be >= 0 and < chunk_size ({self.chunk_size})."
            )

        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
            length_function=len,
            is_separator_regex=False,
        )

    def split_text(self, text: str) -> list[str]:
        """Clean and split raw text into chunk strings; returns [] for blank input."""
        cleaned = clean_text(text)
        if not cleaned:
            return []
        return [chunk.strip() for chunk in self._splitter.split_text(cleaned) if chunk.strip()]

    def chunk_segments(self, segments: Iterable[DocumentSegment]) -> list[DocumentChunk]:
        """Split each segment independently so unrelated pages/documents never mix."""
        chunks: list[DocumentChunk] = []
        per_doc_counter: dict[str, int] = {}

        for segment in segments:
            pieces = self.split_text(segment.content)
            if not pieces:
                continue

            doc_id = segment.document_id
            for piece in pieces:
                idx = per_doc_counter.get(doc_id, 0)
                per_doc_counter[doc_id] = idx + 1
                chunk_id = f"{doc_id}::chunk_{idx}"
                chunks.append(
                    DocumentChunk(
                        chunk_id=chunk_id,
                        document_id=doc_id,
                        filename=segment.filename,
                        file_type=segment.file_type,
                        upload_timestamp=segment.upload_timestamp,
                        content=piece,
                        chunk_index=idx,
                        location=segment.location,
                        page_number=segment.page_number,
                    )
                )

        return chunks

    def chunk_document(self, document: ExtractedDocument) -> list[DocumentChunk]:
        """Clean and chunk an ExtractedDocument into DocumentChunk objects."""
        return self.chunk_segments(document.segments)
