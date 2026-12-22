"""Phase 12A tests: FastAPI REST & SSE backend endpoints with mocked Gemini SDK."""

import json
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from api.server import create_app
from config import GeminiClient, Settings
from rag.assistant_service import DocumentAssistantService


class _FakeAPILLM:
    """Mock Gemini SDK for end-to-end FastAPI tests."""

    def __init__(self) -> None:
        self.models = self

    @staticmethod
    def _vec(text: str) -> list[float]:
        low = text.lower()
        v0 = 1.0 if any(w in low for w in ("fastapi", "python", "architecture", "rag")) else 0.0
        v1 = 1.0 if any(w in low for w in ("budget", "cost", "pricing")) else 0.0
        return [v0, v1, 0.2]

    def embed_content(self, model: str, contents: list[str], config: object):
        return SimpleNamespace(
            embeddings=[SimpleNamespace(values=self._vec(t)) for t in contents]
        )

    def generate_content(self, model: str, contents: str, config: object):
        if "Required sections:" in contents:
            return SimpleNamespace(
                text="## Overview\nSummary ready.\n\n## Key Points\n- FastAPI & RAG."
            )
        return SimpleNamespace(
            text="FastAPI powers the RAG API [Source: spec.txt, Document (TXT)]."
        )


def _create_test_client(tmp_path: Path) -> TestClient:
    settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "assistant.db",
        gemini_api_key="test-key",
        relevance_score_threshold=0.5,
    )
    gemini = GeminiClient(settings=settings, client=_FakeAPILLM())
    service = DocumentAssistantService(settings=settings, gemini_client=gemini)
    app = create_app(service=service)
    return TestClient(app)


def test_health_upload_stream_chat_summarize_export_and_delete(tmp_path: Path) -> None:
    """Full backend API flow from upload -> SSE chat -> summarize -> export -> delete."""
    client = _create_test_client(tmp_path)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["gemini_configured"] is True

    # Upload TXT document
    upload_res = client.post(
        "/api/documents/upload",
        files=[("files", ("spec.txt", b"FastAPI powers the Python RAG architecture.", "text/plain"))],
    )
    assert upload_res.status_code == 200
    body = upload_res.json()
    assert len(body["succeeded"]) == 1
    doc_id = body["succeeded"][0]["document_id"]

    # Create conversation & stream SSE stages
    conv_res = client.post("/api/conversations", json={"title": "New Conversation"})
    assert conv_res.status_code == 200
    conv_id = conv_res.json()["conversation_id"]

    sse_res = client.post(
        "/api/chat/stream",
        json={"conversation_id": conv_id, "question": "What powers the Python architecture?"},
    )
    assert sse_res.status_code == 200
    events = [
        json.loads(line.removeprefix("data: "))
        for line in sse_res.text.splitlines()
        if line.startswith("data: ")
    ]
    stages = [ev["stage"] for ev in events]
    assert stages == [
        "query_received",
        "searching_knowledge",
        "retrieving_passages",
        "generating_response",
        "answer_ready",
    ]
    final_ev = events[-1]
    assert final_ev["grounded"] is True
    assert final_ev["assistant_message"]["sources"][0]["filename"] == "spec.txt"

    # Regenerate stream
    regen_res = client.post(f"/api/chat/{conv_id}/regenerate/stream", json={})
    assert regen_res.status_code == 200
    assert '"stage": "answer_ready"' in regen_res.text

    # Summarize
    sum_res = client.post("/api/summarize", json={"document_ids": [doc_id]})
    assert sum_res.status_code == 200
    assert "## Overview" in sum_res.json()["summary_text"]

    # Export TXT and PDF
    txt_export = client.post(
        "/api/export",
        json={
            "question": "What powers the Python architecture?",
            "answer": final_ev["assistant_message"]["content"],
            "sources": final_ev["assistant_message"]["sources"],
            "format": "txt",
        },
    )
    assert txt_export.status_code == 200
    assert b"spec.txt" in txt_export.content

    pdf_export = client.post(
        "/api/export",
        json={
            "question": "What powers the Python architecture?",
            "answer": final_ev["assistant_message"]["content"],
            "sources": final_ev["assistant_message"]["sources"],
            "format": "pdf",
        },
    )
    assert pdf_export.status_code == 200
    assert pdf_export.content.startswith(b"%PDF")

    # Stats & cleanup delete
    stats_res = client.get("/api/stats")
    assert stats_res.status_code == 200
    assert stats_res.json()["total_documents"] == 1

    del_res = client.delete(f"/api/documents/{doc_id}")
    assert del_res.status_code == 200
    assert client.get("/api/documents").json()["documents"] == []
