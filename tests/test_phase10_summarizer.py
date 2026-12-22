"""Phase 10 tests: Single-doc, multi-doc, and map-reduce large document summarization."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from config import GeminiClient, Settings
from document_processing import DocumentChunk
from summarization import DocumentSummarizer, SummarizationError
from vector_store import ChromaManager


class _FakeSummarySDK:
    """Mock Gemini SDK capturing prompts to verify single-pass vs map-reduce behavior."""

    def __init__(self) -> None:
        self.models = self
        self.prompts: list[str] = []

    def generate_content(self, model: str, contents: str, config: object):
        self.prompts.append(contents)
        if "Required sections:" in contents:
            return SimpleNamespace(
                text=(
                    "## Overview\nSummary generated from source content.\n\n"
                    "## Key Points\n- Point A\n\n"
                    "## Important Findings\n- Finding 1\n\n"
                    "## Important Dates & Facts\n- Launched 2026-01-15"
                )
            )
        return SimpleNamespace(text=f"Batch extract #{len(self.prompts)}: key facts preserved.")


def _setup_chroma(tmp_path: Path) -> ChromaManager:
    settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "assistant.db",
        gemini_api_key="fake-key",
    )
    chroma = ChromaManager(settings=settings)

    short_chunk = DocumentChunk(
        chunk_id="doc-short::chunk_0",
        document_id="doc-short",
        filename="brief.txt",
        file_type="txt",
        upload_timestamp="2026-12-09T00:00:00+00:00",
        content="Launch date is 2026-01-15 with an initial budget of $10,000.",
        chunk_index=0,
        location="Document (TXT)",
    )
    chroma.add_chunks([short_chunk], [[1.0, 0.0, 0.0]])

    long_chunks = [
        DocumentChunk(
            chunk_id=f"doc-long::chunk_{i}",
            document_id="doc-long",
            filename="annual_report.pdf",
            file_type="pdf",
            upload_timestamp="2026-12-09T00:01:00+00:00",
            content=f"Section {i} analysis: " + ("detailed financial performance metrics " * 15),
            chunk_index=i,
            location=f"Page {i + 1}",
            page_number=i + 1,
        )
        for i in range(6)
    ]
    chroma.add_chunks(long_chunks, [[0.0, 1.0, 0.0]] * len(long_chunks))
    return chroma


def test_short_document_uses_single_pass_summary(tmp_path: Path) -> None:
    """Short documents should summarize in a single Gemini call."""
    chroma = _setup_chroma(tmp_path)
    sdk = _FakeSummarySDK()
    gemini = GeminiClient(settings=chroma.settings, client=sdk)
    summarizer = DocumentSummarizer(chroma, gemini_client=gemini, max_chars_per_batch=2000)

    summary = summarizer.summarize_document("doc-short")

    assert summary.strategy_used == "single_pass"
    assert summary.batches_processed == 1
    assert summary.source_filenames == ["brief.txt"]
    assert "## Overview" in summary.summary_text
    assert "## Important Dates & Facts" in summary.summary_text


def test_long_document_uses_map_reduce_strategy(tmp_path: Path) -> None:
    """Large documents exceeding batch size should use hierarchical map-reduce."""
    chroma = _setup_chroma(tmp_path)
    sdk = _FakeSummarySDK()
    gemini = GeminiClient(settings=chroma.settings, client=sdk)
    summarizer = DocumentSummarizer(chroma, gemini_client=gemini, max_chars_per_batch=800)

    summary = summarizer.summarize_document("doc-long")

    assert summary.strategy_used == "map_reduce"
    assert summary.batches_processed > 2
    assert summary.source_filenames == ["annual_report.pdf"]
    assert "## Key Points" in summary.summary_text


def test_multi_document_summarization_combines_sources(tmp_path: Path) -> None:
    """Multi-document summarization should include all selected filenames."""
    chroma = _setup_chroma(tmp_path)
    sdk = _FakeSummarySDK()
    gemini = GeminiClient(settings=chroma.settings, client=sdk)
    summarizer = DocumentSummarizer(chroma, gemini_client=gemini, max_chars_per_batch=1000)

    summary = summarizer.summarize_multiple_documents(["doc-short", "doc-long"])

    assert set(summary.source_filenames) == {"brief.txt", "annual_report.pdf"}
    assert summary.document_ids == ["doc-short", "doc-long"]


def test_empty_or_missing_document_raises_summarization_error(tmp_path: Path) -> None:
    """Missing document IDs or empty list must raise SummarizationError."""
    chroma = _setup_chroma(tmp_path)
    sdk = _FakeSummarySDK()
    gemini = GeminiClient(settings=chroma.settings, client=sdk)
    summarizer = DocumentSummarizer(chroma, gemini_client=gemini)

    with pytest.raises(SummarizationError):
        summarizer.summarize_multiple_documents([])

    with pytest.raises(SummarizationError):
        summarizer.summarize_document("non-existent-id")
