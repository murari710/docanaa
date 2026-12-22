"""Phase 3 tests: Text cleaning, whitespace normalization, chunking, and metadata preservation."""

import pytest

from document_processing import (
    DocumentChunker,
    DocumentSegment,
    ExtractedDocument,
    clean_text,
)


def test_clean_text_normalizes_whitespace_and_preserves_paragraphs() -> None:
    """clean_text should tidy spaces/newlines, remove control chars, and normalize ligatures."""
    raw = "  Hello\t\tworld\x00!  \r\n\r\n\r\n  Second   paragraph with ﬁle.  "
    cleaned = clean_text(raw)
    assert cleaned == "Hello world!\n\nSecond paragraph with file."


def test_clean_text_handles_empty_input() -> None:
    """Blank or None-like empty strings should normalize to empty string."""
    assert clean_text("") == ""
    assert clean_text("   \n\t\r\n  ") == ""


def test_chunker_respects_size_and_overlap() -> None:
    """Consecutive chunks should stay within chunk_size and share overlapping text."""
    words = [f"word{i:03d}" for i in range(60)]
    text = " ".join(words)
    chunker = DocumentChunker(chunk_size=100, chunk_overlap=25)

    chunks = chunker.split_text(text)

    assert len(chunks) > 2
    assert all(len(c) <= 100 for c in chunks)
    # Verify consecutive chunks overlap on shared boundary tokens.
    for prev, curr in zip(chunks, chunks[1:]):
        tail_words = set(prev.split()[-4:])
        head_words = set(curr.split()[:5])
        assert tail_words & head_words, f"Expected overlap between {prev!r} and {curr!r}"


def test_chunker_preserves_metadata_and_isolates_segments() -> None:
    """Chunks must retain page/document metadata and never mix distinct pages or docs."""
    seg_page_1 = DocumentSegment(
        document_id="doc-1",
        filename="manual.pdf",
        file_type="pdf",
        upload_timestamp="2026-12-09T00:00:00+00:00",
        content="Page one discusses authentication. " * 10,
        page_number=1,
        location="Page 1",
    )
    seg_page_2 = DocumentSegment(
        document_id="doc-1",
        filename="manual.pdf",
        file_type="pdf",
        upload_timestamp="2026-12-09T00:00:00+00:00",
        content="Page two discusses vector databases. " * 10,
        page_number=2,
        location="Page 2",
    )
    seg_other_doc = DocumentSegment(
        document_id="doc-2",
        filename="notes.txt",
        file_type="txt",
        upload_timestamp="2026-12-09T00:01:00+00:00",
        content="Unrelated meeting summary text.",
        page_number=None,
        location="Document (TXT)",
    )

    chunker = DocumentChunker(chunk_size=120, chunk_overlap=20)
    chunks = chunker.chunk_segments([seg_page_1, seg_page_2, seg_other_doc])

    doc1_chunks = [c for c in chunks if c.document_id == "doc-1"]
    doc2_chunks = [c for c in chunks if c.document_id == "doc-2"]

    assert len(doc1_chunks) >= 2
    assert [c.chunk_index for c in doc1_chunks] == list(range(len(doc1_chunks)))
    assert all(c.chunk_id == f"doc-1::chunk_{c.chunk_index}" for c in doc1_chunks)

    for chunk in doc1_chunks:
        meta = chunk.to_metadata()
        assert meta["filename"] == "manual.pdf"
        assert meta["document_id"] == "doc-1"
        if chunk.page_number == 1:
            assert "vector databases" not in chunk.content
        elif chunk.page_number == 2:
            assert "authentication" not in chunk.content

    assert len(doc2_chunks) == 1
    assert doc2_chunks[0].page_number is None
    assert doc2_chunks[0].location == "Document (TXT)"
    assert "page_number" not in doc2_chunks[0].to_metadata()


def test_chunk_document_and_empty_input() -> None:
    """chunk_document should handle full ExtractedDocument objects and empty input."""
    chunker = DocumentChunker(chunk_size=150, chunk_overlap=30)
    assert chunker.split_text("   \n  ") == []
    assert chunker.chunk_segments([]) == []

    doc = ExtractedDocument(
        document_id="doc-xyz",
        filename="guide.txt",
        file_type="txt",
        file_hash="abc123",
        file_size_bytes=200,
        upload_timestamp="2026-12-09T00:00:00+00:00",
        stored_path="data/uploads/doc-xyz_guide.txt",
        segments=(
            DocumentSegment(
                document_id="doc-xyz",
                filename="guide.txt",
                file_type="txt",
                upload_timestamp="2026-12-09T00:00:00+00:00",
                content="First sentence. " * 20,
                page_number=None,
                location="Document (TXT)",
            ),
        ),
    )
    chunks = chunker.chunk_document(doc)
    assert len(chunks) >= 2
    assert all(c.filename == "guide.txt" for c in chunks)


def test_chunker_validates_configuration() -> None:
    """Invalid chunk_size or chunk_overlap should raise ValueError."""
    with pytest.raises(ValueError, match="chunk_size"):
        DocumentChunker(chunk_size=0, chunk_overlap=0)

    with pytest.raises(ValueError, match="chunk_overlap"):
        DocumentChunker(chunk_size=100, chunk_overlap=100)

    with pytest.raises(ValueError, match="chunk_overlap"):
        DocumentChunker(chunk_size=100, chunk_overlap=-5)
