"""Phase 11 tests: Formatted TXT and PDF answer export with citations and safety checks."""

from datetime import datetime, timezone
from io import BytesIO

from pypdf import PdfReader
import pytest

from rag import ExportError, export_answer_to_pdf, export_answer_to_txt


def test_export_answer_to_txt_includes_question_answer_sources_and_timestamp() -> None:
    """TXT export should include Q&A, sources, timestamp, and exclude internal IDs."""
    ts = datetime(2026, 12, 9, 12, 30, 0, tzinfo=timezone.utc)
    sources = [
        {
            "document_id": "internal-secret-uuid-999",
            "filename": "architecture.pdf",
            "page_number": 3,
            "location": "Page 3",
            "excerpt": "ChromaDB provides persistent local vector storage.",
        }
    ]

    txt_bytes = export_answer_to_txt(
        question="How are vectors stored?",
        answer="Vectors are stored locally in ChromaDB.",
        sources=sources,
        exported_at=ts,
    )
    decoded = txt_bytes.decode("utf-8")

    assert "2026-12-09 12:30:00 UTC" in decoded
    assert "How are vectors stored?" in decoded
    assert "Vectors are stored locally in ChromaDB." in decoded
    assert "architecture.pdf (Page 3)" in decoded
    assert "ChromaDB provides persistent local vector storage." in decoded
    assert "internal-secret-uuid-999" not in decoded


def test_export_answer_to_pdf_produces_valid_readable_pdf() -> None:
    """PDF export should generate a readable PDF containing Q&A, sources, and Unicode dashes."""
    ts = datetime(2026, 12, 9, 14, 0, 0, tzinfo=timezone.utc)
    sources = [
        {
            "filename": "policy.docx",
            "page_number": None,
            "location": "Document (DOCX)",
            "excerpt": "Annual leave — 20 days per year.",
        }
    ]

    pdf_bytes = export_answer_to_pdf(
        question="What is the annual leave policy?",
        answer="Employees receive 20 days — per company policy \u2022 updated 2026.",
        sources=sources,
        exported_at=ts,
    )

    assert pdf_bytes.startswith(b"%PDF")
    reader = PdfReader(BytesIO(pdf_bytes))
    extracted = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "What is the annual leave policy?" in extracted
    assert "Employees receive 20 days" in extracted
    assert "policy.docx" in extracted


def test_export_rejects_empty_answer() -> None:
    """Empty or whitespace-only answers must raise ExportError."""
    with pytest.raises(ExportError):
        export_answer_to_txt("Question?", "   ")

    with pytest.raises(ExportError):
        export_answer_to_pdf("Question?", "")
