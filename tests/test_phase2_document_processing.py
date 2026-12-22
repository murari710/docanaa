"""Phase 2 tests: Document upload, validation, extraction, metadata, and error handling."""

from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfWriter
import pytest

from config.settings import Settings
from document_processing import (
    DocumentExtractionError,
    DocumentManager,
    DuplicateDocumentError,
    EmptyDocumentError,
    EncryptedDocumentError,
    FileSizeError,
    UnsupportedFileTypeError,
    sanitize_filename,
)


def _build_pdf_bytes(pages: list[str]) -> bytes:
    """Build a minimal, valid multi-page PDF with extractable Helvetica text."""
    objects: list[bytes] = []

    def add_obj(body: str | bytes) -> int:
        data = body.encode("latin-1") if isinstance(body, str) else body
        objects.append(data)
        return len(objects)

    catalog_id = add_obj("")  # placeholder 1
    pages_id = add_obj("")    # placeholder 2
    font_id = add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    page_ids: list[int] = []
    for text in pages:
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
        content_obj = (
            b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream"
        )
        content_id = add_obj(content_obj)
        page_id = add_obj(
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>"
        )
        page_ids.append(page_id)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("latin-1")
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin-1")

    buffer = BytesIO()
    buffer.write(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(buffer.tell())
        buffer.write(f"{idx} 0 obj\n".encode("ascii"))
        buffer.write(obj)
        buffer.write(b"\nendobj\n")

    xref_pos = buffer.tell()
    buffer.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buffer.write(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        buffer.write(f"{offset:010d} 00000 n \n".encode("ascii"))
    buffer.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
        f"startxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buffer.getvalue()


def _build_docx_bytes(paragraphs: list[str], table_rows: list[list[str]] | None = None) -> bytes:
    """Create a valid DOCX file in memory."""
    doc = Document()
    for para in paragraphs:
        doc.add_paragraph(para)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, cell_text in enumerate(row):
                table.cell(r_idx, c_idx).text = cell_text
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_manager(tmp_path: Path, max_mb: int = 5) -> DocumentManager:
    settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "assistant.db",
        max_file_size_mb=max_mb,
    )
    return DocumentManager(settings=settings)


def test_pdf_extraction_tracks_pages_and_metadata(tmp_path: Path) -> None:
    """PDF extraction should preserve per-page text, page numbers, and metadata."""
    manager = _make_manager(tmp_path)
    pdf_bytes = _build_pdf_bytes(["Alpha page one", "Beta page two"])

    doc = manager.process_bytes("research_paper.pdf", pdf_bytes)

    assert doc.filename == "research_paper.pdf"
    assert doc.file_type == "pdf"
    assert doc.total_pages == 2
    assert len(doc.segments) == 2
    assert doc.segments[0].page_number == 1
    assert doc.segments[0].location == "Page 1"
    assert "Alpha page one" in doc.segments[0].content
    assert doc.segments[1].page_number == 2
    assert doc.segments[1].location == "Page 2"
    assert "Beta page two" in doc.segments[1].content
    assert Path(doc.stored_path).is_file()


def test_docx_extraction_includes_paragraphs_and_tables(tmp_path: Path) -> None:
    """DOCX extraction should extract paragraphs and tables with document-level location."""
    manager = _make_manager(tmp_path)
    docx_bytes = _build_docx_bytes(
        paragraphs=["Project Overview", "Quarterly budget details."],
        table_rows=[["Department", "Budget"], ["AI Lab", "$12000"]],
    )

    doc = manager.process_bytes("report.docx", docx_bytes)

    assert doc.file_type == "docx"
    assert doc.total_pages is None
    assert len(doc.segments) == 1
    assert doc.segments[0].page_number is None
    assert doc.segments[0].location == "Document (DOCX)"
    assert "Project Overview" in doc.segments[0].content
    assert "AI Lab | $12000" in doc.segments[0].content


def test_txt_extraction_preserves_metadata(tmp_path: Path) -> None:
    """TXT extraction should decode UTF-8 text and attach document metadata."""
    manager = _make_manager(tmp_path)
    doc = manager.process_bytes("notes.txt", b"Meeting notes: finalize RAG architecture.")

    assert doc.file_type == "txt"
    assert doc.total_pages is None
    assert len(doc.segments) == 1
    assert doc.segments[0].location == "Document (TXT)"
    assert "finalize RAG architecture" in doc.segments[0].content
    meta = doc.segments[0].to_metadata()
    assert meta["filename"] == "notes.txt"
    assert meta["document_id"] == doc.document_id


def test_multiple_document_upload_categorizes_results(tmp_path: Path) -> None:
    """Batch upload should separate succeeded, duplicate, and failed files."""
    manager = _make_manager(tmp_path)
    pdf_bytes = _build_pdf_bytes(["First PDF page"])
    docx_bytes = _build_docx_bytes(["Word doc body"])

    batch = manager.process_multiple(
        [
            ("one.pdf", pdf_bytes),
            ("two.docx", docx_bytes),
            ("duplicate_one.pdf", pdf_bytes),
            ("bad.exe", b"mz-binary"),
            ("empty.txt", b""),
        ]
    )

    assert len(batch.succeeded) == 2
    assert len(batch.duplicates) == 1
    assert batch.duplicates[0].filename == "duplicate_one.pdf"
    assert len(batch.failed) == 2


def test_duplicate_detection_and_unregister(tmp_path: Path) -> None:
    """Duplicate content should be rejected until unregistered."""
    manager = _make_manager(tmp_path)
    content = b"Unique content string"
    doc = manager.process_bytes("first.txt", content)

    with pytest.raises(DuplicateDocumentError):
        manager.process_bytes("second.txt", content)

    manager.unregister_hash(doc.file_hash)
    reuploaded = manager.process_bytes("second.txt", content)
    assert reuploaded.filename == "second.txt"


def test_rejects_unsupported_and_oversized_files(tmp_path: Path) -> None:
    """Unsupported extensions, empty byte files, and oversized files must fail."""
    manager = _make_manager(tmp_path, max_mb=1)

    with pytest.raises(UnsupportedFileTypeError):
        manager.process_bytes("script.py", b"print('hi')")

    with pytest.raises(FileSizeError):
        manager.process_bytes("empty.txt", b"")

    oversized = b"a" * (1024 * 1024 + 1)
    with pytest.raises(FileSizeError):
        manager.process_bytes("huge.txt", oversized)


def test_rejects_empty_text_documents(tmp_path: Path) -> None:
    """Documents with zero extractable text must raise EmptyDocumentError and not persist."""
    manager = _make_manager(tmp_path)

    with pytest.raises(EmptyDocumentError):
        manager.process_bytes("whitespace.txt", b"   \n\t  ")

    blank_docx = _build_docx_bytes([])
    with pytest.raises(EmptyDocumentError):
        manager.process_bytes("blank.docx", blank_docx)

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    blank_pdf_buf = BytesIO()
    writer.write(blank_pdf_buf)
    with pytest.raises(EmptyDocumentError):
        manager.process_bytes("blank.pdf", blank_pdf_buf.getvalue())

    assert list((tmp_path / "data" / "uploads").iterdir()) == []


def test_handles_corrupted_and_encrypted_documents(tmp_path: Path) -> None:
    """Corrupted files and password-protected PDFs must raise explicit errors."""
    manager = _make_manager(tmp_path)

    with pytest.raises(DocumentExtractionError):
        manager.process_bytes("corrupt.pdf", b"%PDF-1.4\ncorrupt-payload")

    with pytest.raises(DocumentExtractionError):
        manager.process_bytes("corrupt.docx", b"not-a-zip-archive")

    with pytest.raises(DocumentExtractionError):
        manager.process_bytes("binary.txt", b"\x00\x01\x02\x03")

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret123")
    enc_buf = BytesIO()
    writer.write(enc_buf)
    with pytest.raises(EncryptedDocumentError):
        manager.process_bytes("locked.pdf", enc_buf.getvalue())


def test_sanitize_filename_prevents_path_traversal() -> None:
    """Path traversal attempts should be stripped to a safe filename."""
    assert sanitize_filename("../../etc/passwd.txt") == "passwd.txt"
    assert sanitize_filename("C:\\Users\\test\\my report?.pdf") == "my report_.pdf"
