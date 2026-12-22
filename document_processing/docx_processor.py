"""DOCX document text extraction using python-docx."""

from pathlib import Path
import zipfile

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from document_processing.exceptions import DocumentExtractionError, EmptyDocumentError
from document_processing.models import DocumentSegment


def extract_docx_segments(
    file_path: Path,
    document_id: str,
    original_filename: str,
    upload_timestamp: str,
) -> tuple[DocumentSegment, ...]:
    """Extract paragraph and table text from a DOCX file with document-level metadata.

    Raises:
        DocumentExtractionError: If the DOCX archive is corrupted or invalid.
        EmptyDocumentError: If the document contains no extractable text.
    """
    try:
        doc = Document(str(file_path))
    except (PackageNotFoundError, zipfile.BadZipFile, OSError, ValueError, KeyError) as exc:
        raise DocumentExtractionError(
            f"Failed to open DOCX '{original_filename}': file may be corrupted."
        ) from exc

    text_blocks: list[str] = []

    for paragraph in doc.paragraphs:
        cleaned = paragraph.text.strip()
        if cleaned:
            text_blocks.append(cleaned)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                text_blocks.append(" | ".join(row_cells))

    combined_text = "\n\n".join(text_blocks).strip()
    if not combined_text:
        raise EmptyDocumentError(
            f"DOCX '{original_filename}' contains no extractable text."
        )

    return (
        DocumentSegment(
            document_id=document_id,
            filename=original_filename,
            file_type="docx",
            upload_timestamp=upload_timestamp,
            content=combined_text,
            page_number=None,
            location="Document (DOCX)",
        ),
    )
