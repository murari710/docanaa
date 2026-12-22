"""PDF document text extraction using pypdf."""

from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError

from document_processing.exceptions import (
    DocumentExtractionError,
    EmptyDocumentError,
    EncryptedDocumentError,
)
from document_processing.models import DocumentSegment


def extract_pdf_segments(
    file_path: Path,
    document_id: str,
    original_filename: str,
    upload_timestamp: str,
) -> tuple[DocumentSegment, ...]:
    """Extract text per page from a PDF file while preserving page metadata.

    Raises:
        EncryptedDocumentError: If the PDF is password-protected and cannot be decrypted.
        DocumentExtractionError: If the PDF is corrupted or unreadable.
        EmptyDocumentError: If no extractable text is found across any page.
    """
    try:
        reader = PdfReader(str(file_path))
    except (PdfReadError, OSError, ValueError, EOFError) as exc:
        raise DocumentExtractionError(
            f"Failed to open PDF '{original_filename}': file may be corrupted."
        ) from exc

    if reader.is_encrypted:
        try:
            decrypt_status = reader.decrypt("")
        except (PdfReadError, NotImplementedError, ValueError) as exc:
            raise EncryptedDocumentError(
                f"PDF '{original_filename}' is password-protected and cannot be processed."
            ) from exc
        if decrypt_status == 0:
            raise EncryptedDocumentError(
                f"PDF '{original_filename}' is password-protected and requires a password."
            )

    segments: list[DocumentSegment] = []
    try:
        for page_index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            segments.append(
                DocumentSegment(
                    document_id=document_id,
                    filename=original_filename,
                    file_type="pdf",
                    upload_timestamp=upload_timestamp,
                    content=text,
                    page_number=page_index,
                    location=f"Page {page_index}",
                )
            )
    except FileNotDecryptedError as exc:
        raise EncryptedDocumentError(
            f"PDF '{original_filename}' is encrypted and could not be decrypted."
        ) from exc
    except (PdfReadError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise DocumentExtractionError(
            f"Failed to extract text from PDF '{original_filename}': {exc}"
        ) from exc

    if not segments:
        raise EmptyDocumentError(
            f"PDF '{original_filename}' contains no extractable text."
        )

    return tuple(segments)
