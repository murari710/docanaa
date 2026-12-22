"""Phase 6 tests: Semantic search, relevance filtering, and multi-document retrieval."""

from pathlib import Path

import pytest

from config.settings import Settings
from document_processing import DocumentChunk
from embeddings import GeminiEmbeddingGenerator
from rag.retriever import SemanticRetriever
from vector_store import ChromaManager


class _KeywordVectorClient:
    """Deterministic fake embedding client mapping topics to orthogonal axes."""

    def __init__(self) -> None:
        self.models = self

    @staticmethod
    def _vector_for(text: str) -> list[float]:
        low = text.lower()
        v0 = 1.0 if any(w in low for w in ("python", "fastapi", "backend", "api")) else 0.0
        v1 = 1.0 if any(w in low for w in ("budget", "finance", "revenue", "cost")) else 0.0
        v2 = 1.0 if any(w in low for w in ("policy", "leave", "vacation", "hr")) else 0.0
        v3 = 0.2  # small baseline so no zero-norm vectors occur
        return [v0, v1, v2, v3]

    def embed_content(self, model: str, contents: list[str], config: object):
        from types import SimpleNamespace

        return SimpleNamespace(
            embeddings=[SimpleNamespace(values=self._vector_for(text)) for text in contents]
        )


def _setup_retriever(tmp_path: Path) -> SemanticRetriever:
    settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "assistant.db",
        gemini_api_key="fake-key",
        retrieval_top_k=4,
        relevance_score_threshold=0.5,
    )
    embedder = GeminiEmbeddingGenerator(settings=settings, client=_KeywordVectorClient())
    chroma = ChromaManager(settings=settings)

    chunks = [
        DocumentChunk(
            chunk_id="doc-tech::chunk_0",
            document_id="doc-tech",
            filename="architecture.pdf",
            file_type="pdf",
            upload_timestamp="2026-12-09T00:00:00+00:00",
            content="The backend service uses Python and FastAPI for REST API endpoints.",
            chunk_index=0,
            location="Page 2",
            page_number=2,
        ),
        DocumentChunk(
            chunk_id="doc-fin::chunk_0",
            document_id="doc-fin",
            filename="budget.docx",
            file_type="docx",
            upload_timestamp="2026-12-09T00:01:00+00:00",
            content="The 2026 cloud backend API budget is $15,000 for infrastructure cost.",
            chunk_index=0,
            location="Document (DOCX)",
            page_number=None,
        ),
        DocumentChunk(
            chunk_id="doc-hr::chunk_0",
            document_id="doc-hr",
            filename="hr_policy.txt",
            file_type="txt",
            upload_timestamp="2026-12-09T00:02:00+00:00",
            content="Employees receive 20 days of annual vacation leave per HR policy.",
            chunk_index=0,
            location="Document (TXT)",
            page_number=None,
        ),
    ]
    vectors = embedder.embed_chunks(chunks)
    chroma.add_chunks(chunks, vectors)
    return SemanticRetriever(embedder, chroma, settings=settings)


def test_retrieves_single_document_with_preserved_metadata(tmp_path: Path) -> None:
    """Single-topic query should retrieve the relevant passage with page metadata."""
    retriever = _setup_retriever(tmp_path)
    result = retriever.retrieve("How many vacation days does HR policy give?")

    assert result.has_relevant_context is True
    assert result.chunks[0].filename == "hr_policy.txt"
    assert result.chunks[0].location == "Document (TXT)"
    citation = result.chunks[0].to_citation()
    assert citation["filename"] == "hr_policy.txt"
    assert "vacation" in citation["excerpt"].lower()


def test_retrieves_across_multiple_documents(tmp_path: Path) -> None:
    """Multi-topic query should surface chunks from multiple relevant documents."""
    retriever = _setup_retriever(tmp_path)
    result = retriever.retrieve("What is the Python backend API architecture and its budget cost?")

    assert result.has_relevant_context is True
    assert "architecture.pdf" in result.source_filenames
    assert "budget.docx" in result.source_filenames
    assert set(result.document_ids) >= {"doc-tech", "doc-fin"}


def test_filters_out_unrelated_queries(tmp_path: Path) -> None:
    """Completely unrelated queries should return no relevant chunks."""
    retriever = _setup_retriever(tmp_path)
    result = retriever.retrieve("What is the recipe for chocolate lava cake?")

    assert result.has_relevant_context is False
    assert result.chunks == ()


def test_handles_empty_collection_and_blank_query(tmp_path: Path) -> None:
    """Empty vector store returns empty RetrievalResult; blank query raises ValueError."""
    settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "assistant.db",
        gemini_api_key="fake-key",
    )
    embedder = GeminiEmbeddingGenerator(settings=settings, client=_KeywordVectorClient())
    chroma = ChromaManager(settings=settings)
    retriever = SemanticRetriever(embedder, chroma, settings=settings)

    empty_res = retriever.retrieve("Any question")
    assert empty_res.has_relevant_context is False

    with pytest.raises(ValueError, match="empty"):
        retriever.retrieve("   ")
