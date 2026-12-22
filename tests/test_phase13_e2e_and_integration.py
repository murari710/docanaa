"""Phase 13 tests: Complete end-to-end journey and integration verification."""

from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

from docx import Document
from pypdf import PdfReader
import pytest

from config import GeminiClient, Settings
from rag.assistant_service import DocumentAssistantService
from rag.prompt_templates import UNANSWERABLE_FALLBACK_MESSAGE


def _make_pdf(pages: list[str]) -> bytes:
    """Create a minimal valid multi-page PDF with extractable text."""
    objects: list[bytes] = []

    def add_obj(body: str | bytes) -> int:
        objects.append(body.encode("latin-1") if isinstance(body, str) else body)
        return len(objects)

    catalog_id = add_obj("")
    pages_id = add_obj("")
    font_id = add_obj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []

    for text in pages:
        esc = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({esc}) Tj ET".encode("latin-1")
        cid = add_obj(b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream")
        pid = add_obj(
            f"<< /Type /Page /Parent {pages_id} 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {cid} 0 R >>"
        )
        page_ids.append(pid)

    kids = " ".join(f"{pid} 0 R" for pid in page_ids)
    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode("latin-1")
    objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("latin-1")

    buf = BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(buf.tell())
        buf.write(f"{idx} 0 obj\n".encode("ascii"))
        buf.write(obj)
        buf.write(b"\nendobj\n")
    xref = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def _make_docx(paragraphs: list[str]) -> bytes:
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


class _FakeE2EGeminiSDK:
    """Deterministic mocked Gemini SDK for end-to-end integration tests."""

    def __init__(self) -> None:
        self.models = self

    @staticmethod
    def _vec(text: str) -> list[float]:
        low = text.lower()
        v0 = 1.0 if any(w in low for w in ("chroma", "vector", "retrieval", "architecture", "system")) else 0.0
        v1 = 1.0 if any(w in low for w in ("budget", "cost", "server", "hosting", "price")) else 0.0
        v2 = 1.0 if any(w in low for w in ("deadline", "release", "launch", "october", "schedule")) else 0.0
        return [v0, v1, v2, 0.2]

    def embed_content(self, model: str, contents: list[str], config: object):
        return SimpleNamespace(
            embeddings=[SimpleNamespace(values=self._vec(t)) for t in contents]
        )

    def generate_content(self, model: str, contents: str, config: object):
        if "Required sections:" in contents:
            return SimpleNamespace(
                text=(
                    "## Overview\nCombined system summary.\n\n"
                    "## Key Points\n- ChromaDB vector retrieval\n- Monthly hosting budget $40\n\n"
                    "## Important Findings\n- Release scheduled for October 15.\n\n"
                    "## Important Dates & Facts\n- October 15 launch; $40/month."
                )
            )
        if "budget" in contents.lower() and "architecture" in contents.lower():
            return SimpleNamespace(
                text=(
                    "The system uses ChromaDB for vector retrieval [Source: architecture.pdf, Page 1] "
                    "with a hosting budget of $40/month [Source: budget.docx, Document (DOCX)]."
                )
            )
        if "october" in contents.lower() or "deadline" in contents.lower() or "release" in contents.lower():
            return SimpleNamespace(
                text="The release launch is scheduled for October 15 [Source: roadmap.txt, Document (TXT)]."
            )
        return SimpleNamespace(
            text="ChromaDB handles vector retrieval [Source: architecture.pdf, Page 1]."
        )


def _build_service(tmp_path: Path) -> DocumentAssistantService:
    settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "assistant.db",
        gemini_api_key="e2e-mock-key",
        relevance_score_threshold=0.5,
    )
    gemini = GeminiClient(settings=settings, client=_FakeE2EGeminiSDK())
    return DocumentAssistantService(settings=settings, gemini_client=gemini)


def test_full_end_to_end_journey_including_restart_and_exports(tmp_path: Path) -> None:
    """E2E: Upload PDF+DOCX+TXT -> single & multi-doc Q&A -> summary -> restart -> continue -> export."""
    service = _build_service(tmp_path)

    # 1-3. Upload PDF, DOCX, and TXT simultaneously
    pdf_bytes = _make_pdf(
        [
            "ChromaDB provides persistent vector retrieval for the system architecture.",
            "Security controls isolate document text from system prompts.",
        ]
    )
    docx_bytes = _make_docx(["The monthly cloud hosting budget cost is $40 per month."])
    txt_bytes = b"Product release schedule: public launch deadline is October 15."

    upload_res = service.upload_documents(
        [
            ("architecture.pdf", pdf_bytes),
            ("budget.docx", docx_bytes),
            ("roadmap.txt", txt_bytes),
        ]
    )
    assert len(upload_res["succeeded"]) == 3
    assert upload_res["duplicates"] == []
    assert upload_res["failed"] == []

    # 4. Single-document question
    conv = service.create_conversation("E2E Verification Session")
    conv_id = conv["conversation_id"]

    single_ans = service.ask_question(conv_id, "When is the release launch deadline?")
    assert single_ans["grounded"] is True
    assert single_ans["source_filenames"] == ["roadmap.txt"]
    assert "October 15" in single_ans["assistant_message"]["content"]

    # 5-6. Multi-document question + source citations
    multi_ans = service.ask_question(
        conv_id,
        "Compare the vector retrieval architecture and monthly hosting budget cost.",
    )
    assert multi_ans["grounded"] is True
    assert set(multi_ans["source_filenames"]) >= {"architecture.pdf", "budget.docx"}
    citations = multi_ans["assistant_message"]["sources"]
    assert any(c["filename"] == "architecture.pdf" and c["page_number"] == 1 for c in citations)

    # Unrelated question must not hallucinate
    unrelated = service.ask_question(conv_id, "Who won the 2010 NBA finals?")
    assert unrelated["grounded"] is False
    assert unrelated["assistant_message"]["content"] == UNANSWERABLE_FALLBACK_MESSAGE

    # 7. Generate multi-document summary
    doc_ids = [d["document_id"] for d in service.list_documents()]
    summary = service.summarize_documents(doc_ids)
    assert "## Overview" in summary["summary_text"]
    assert len(summary["source_filenames"]) == 3

    # 8-10. Simulate application restart & reopen conversation
    restarted_service = _build_service(tmp_path)
    assert len(restarted_service.list_documents()) == 3

    # Duplicate upload must still be detected after restart!
    dup_check = restarted_service.upload_documents([("roadmap_copy.txt", txt_bytes)])
    assert len(dup_check["duplicates"]) == 1

    reopened_history = restarted_service.get_conversation_messages(conv_id)
    assert len(reopened_history) == 6  # 3 user + 3 assistant messages

    follow_up = restarted_service.ask_question(conv_id, "Remind me about ChromaDB retrieval.")
    assert follow_up["grounded"] is True

    # 11. Export answer as TXT and PDF
    txt_export = restarted_service.export_answer(
        question="Compare architecture and budget",
        answer=multi_ans["assistant_message"]["content"],
        sources=citations,
        fmt="txt",
    )
    assert b"architecture.pdf (Page 1)" in txt_export

    pdf_export = restarted_service.export_answer(
        question="Compare architecture and budget",
        answer=multi_ans["assistant_message"]["content"],
        sources=citations,
        fmt="pdf",
    )
    reader = PdfReader(BytesIO(pdf_export))
    pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
    assert "architecture.pdf" in pdf_text
    assert "ChromaDB" in pdf_text
