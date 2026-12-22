"""Summarization package for single- and multi-document structured summaries."""

from summarization.summarizer import (
    DocumentSummarizer,
    DocumentSummary,
    SummarizationError,
)

__all__ = ["DocumentSummarizer", "DocumentSummary", "SummarizationError"]
