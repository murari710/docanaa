"""Retrieval-Augmented Generation (RAG), service facade, and answer export package."""

from rag.assistant_service import DocumentAssistantService
from rag.exporter import ExportError, export_answer_to_pdf, export_answer_to_txt
from rag.prompt_templates import (
    SYSTEM_INSTRUCTION,
    UNANSWERABLE_FALLBACK_MESSAGE,
    AnswerStyle,
    build_rag_prompt,
    determine_answer_style,
)
from rag.rag_pipeline import RAGAnswer, RAGPipeline
from rag.retriever import RetrievalResult, RetrievedChunk, SemanticRetriever

__all__ = [
    "AnswerStyle",
    "DocumentAssistantService",
    "ExportError",
    "RAGAnswer",
    "RAGPipeline",
    "RetrievalResult",
    "RetrievedChunk",
    "SYSTEM_INSTRUCTION",
    "SemanticRetriever",
    "UNANSWERABLE_FALLBACK_MESSAGE",
    "build_rag_prompt",
    "determine_answer_style",
    "export_answer_to_pdf",
    "export_answer_to_txt",
]
