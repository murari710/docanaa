"""Phase 5 tests: Persistent ChromaDB storage, metadata integrity, deduplication, and deletion."""

from pathlib import Path

import pytest

from config.settings import Settings
from document_processing import DocumentChunk
from vector_store import (
    ChromaManager,
    IncompatibleEmbeddingConfigError,
    VectorStoreError,
)


def _make_chunk(
    doc_id: str,
    filename: str,
    idx: int,
    content: str,
    page_number: int | None = 1,
) -> DocumentChunk:
    return DocumentChunk(
        chunk_id=f"{doc_id}::chunk_{idx}",
        document_id=doc_id,
        filename=filename,
        file_type="pdf" if page_number is not None else "txt",
        upload_timestamp=f"2026-12-09T00:0{idx}:00+00:00",
        content=content,
        chunk_index=idx,
        location=f"Page {page_number}" if page_number is not None else "Document (TXT)",
        page_number=page_number,
    )


def _make_settings(tmp_path: Path, model: str = "gemini-embedding-001") -> Settings:
    return Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "assistant.db",
        gemini_embedding_model=model,
    )


def test_insert_retrieve_and_persistence_across_restart(tmp_path: Path) -> None:
    """Chunks and metadata should persist across ChromaManager re-instantiation."""
    settings = _make_settings(tmp_path)
    manager = ChromaManager(settings=settings)

    chunks = [
        _make_chunk("doc-1", "a.pdf", 0, "Alpha neural network details.", page_number=1),
        _make_chunk("doc-1", "a.pdf", 1, "Alpha training schedule.", page_number=2),
        _make_chunk("doc-2", "b.txt", 0, "Beta financial summary.", page_number=None),
    ]
    vectors = [
        [1.0, 0.0, 0.0, 0.0],
        [0.9, 0.1, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
    ]

    added = manager.add_chunks(chunks, vectors, file_hash="hash-doc-1")
    assert added == 3
    assert manager.count() == 3

    # Simulate application restart by creating a new ChromaManager on the same path.
    restarted = ChromaManager(settings=settings)
    assert restarted.count() == 3

    docs = restarted.list_documents()
    assert len(docs) == 2
    assert {d.document_id for d in docs} == {"doc-1", "doc-2"}

    results = restarted.query_similar([1.0, 0.0, 0.0, 0.0], top_k=2)
    assert len(results) == 2
    assert results[0].metadata["filename"] == "a.pdf"
    assert results[0].metadata["page_number"] == 1
    assert results[0].similarity_score > 0.9


def test_duplicate_chunks_are_skipped_and_deletion_cleans_all_chunks(tmp_path: Path) -> None:
    """Re-adding identical chunk IDs should skip duplicates; delete removes all chunks."""
    settings = _make_settings(tmp_path)
    manager = ChromaManager(settings=settings)

    chunks = [
        _make_chunk("doc-1", "a.pdf", 0, "Chunk zero"),
        _make_chunk("doc-1", "a.pdf", 1, "Chunk one"),
    ]
    vectors = [[1.0, 0.0], [0.0, 1.0]]

    assert manager.add_chunks(chunks, vectors) == 2
    assert manager.add_chunks(chunks, vectors) == 0
    assert manager.count() == 2

    removed = manager.delete_document("doc-1")
    assert removed == 2
    assert manager.count() == 0
    assert manager.list_documents() == []


def test_incompatible_embedding_model_or_dimension_raises_error(tmp_path: Path) -> None:
    """Incompatible embedding model or vector dimension must fail safely."""
    settings_v1 = _make_settings(tmp_path, model="gemini-embedding-001")
    manager_v1 = ChromaManager(settings=settings_v1)
    manager_v1.add_chunks(
        [_make_chunk("doc-1", "a.pdf", 0, "Initial vector")],
        [[1.0, 0.0, 0.0]],
    )

    with pytest.raises(IncompatibleEmbeddingConfigError):
        manager_v1.add_chunks(
            [_make_chunk("doc-2", "b.pdf", 0, "Wrong dim vector")],
            [[1.0, 0.0, 0.0, 0.0]],
        )

    settings_v2 = _make_settings(tmp_path, model="other-embedding-model")
    with pytest.raises(IncompatibleEmbeddingConfigError):
        ChromaManager(settings=settings_v2)


def test_rejects_empty_vectors_or_missing_metadata(tmp_path: Path) -> None:
    """Empty vectors or missing metadata fields must raise VectorStoreError."""
    manager = ChromaManager(settings=_make_settings(tmp_path))
    bad_chunk = _make_chunk("doc-1", "", 0, "Missing filename")
    with pytest.raises(VectorStoreError, match="filename"):
        manager.add_chunks([bad_chunk], [[1.0, 0.0]])
