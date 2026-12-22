"""Plain text (.txt) document extraction with safe encoding detection."""

from pathlib import Path

from document_processing.exceptions import DocumentExtractionError, EmptyDocumentError
from document_processing.models import DocumentSegment

_FALLBACK_ENCODINGS = ("utf-8-sig", "utf-8", "utf-16", "cp1252")


def extract_txt_segments(
    file_path: Path,
    document_id: str,
    original_filename: str,
    upload_timestamp: str,
) -> tuple[DocumentSegment, ...]:
    """Read and validate text content from a plain-text file.

    Raises:
        DocumentExtractionError: If the file contains binary data or cannot be decoded.
        EmptyDocumentError: If the decoded text is blank or whitespace-only.
    """
    try:
        raw_bytes = file_path.read_bytes()
    except OSError as exc:
        raise DocumentExtractionError(
            f"Failed to read TXT file '{original_filename}': {exc}"
        ) from exc

    # UTF-16 legitimately uses NUL bytes; check UTF-16 BOM before rejecting NULs.
    has_utf16_bom = raw_bytes.startswith((b"\xff\xfe", b"\xfe\xff"))
    if not has_utf16_bom and b"\x00" in raw_bytes:
        raise DocumentExtractionError(
            f"File '{original_filename}' appears to contain binary data rather than plain text."
        )

    decoded_text: str | None = None
    for encoding in _FALLBACK_ENCODINGS:
        try:
            decoded_text = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded_text is None:
        raise DocumentExtractionError(
            f"Failed to decode TXT file '{original_filename}' as UTF-8 or Windows-1252 text."
        )

    cleaned_text = decoded_text.strip()
    if not cleaned_text:
        raise EmptyDocumentError(
            f"TXT file '{original_filename}' contains no extractable text."
        )

    return (
        DocumentSegment(
            document_id=document_id,
            filename=original_filename,
            file_type="txt",
            upload_timestamp=upload_timestamp,
            content=cleaned_text,
            page_number=None,
            location="Document (TXT)",
        ),
    )
