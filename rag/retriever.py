"""Semantic search and relevance-filtered retrieval over ChromaDB chunks."""

from dataclasses import dataclass
import re
from typing import Sequence

from config.settings import Settings, get_settings
from embeddings.embedding_generator import GeminiEmbeddingGenerator
from vector_store.chroma_manager import ChromaManager, VectorSearchRecord

_STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "how", "i", "in", "is", "it", "of", "on", "or", "that",
        "the", "their", "them", "these", "this", "to", "was", "were", "what",
        "when", "where", "which", "who", "why", "will", "with",
    }
)
_WORD_RE = re.compile(r"[A-Za-z0-9]{2,}")


def _extract_keywords(text: str) -> set[str]:
    """Extract lowercase content keywords excluding common English stopwords."""
    tokens = {tok.lower() for tok in _WORD_RE.findall(text)}
    return {tok for tok in tokens if tok not in _STOPWORDS}


def _keyword_overlap_ratio(query_keywords: set[str], content: str) -> float:
    """Compute fraction of query content keywords present in chunk text."""
    if not query_keywords:
        return 0.0
    content_tokens = {tok.lower() for tok in _WORD_RE.findall(content)}
    matches = query_keywords & content_tokens
    return len(matches) / len(query_keywords)


def _make_excerpt(text: str, max_chars: int = 280) -> str:
    """Create a concise readable excerpt for UI source citations."""
    compact = " ".join(text.split())
    if len(compact) <= max_chars:
        return compact
    return compact[: max_chars - 3].rstrip() + "..."


@dataclass(frozen=True)
class RetrievedChunk:
    """A relevance-filtered passage ready for RAG context and source citation."""

    chunk_id: str
    document_id: str
    filename: str
    file_type: str
    location: str
    content: str
    excerpt: str
    similarity_score: float
    relevance_score: float
    page_number: int | None = None

    def to_citation(self) -> dict[str, str | int | float | None]:
        """Return structured citation metadata safe for storage and display."""
        return {
            "chunk_id": self.chunk_id,
            "document_id": self.document_id,
            "filename": self.filename,
            "file_type": self.file_type,
            "page_number": self.page_number,
            "location": self.location,
            "excerpt": self.excerpt,
            "similarity_score": round(self.similarity_score, 4),
        }


@dataclass(frozen=True)
class RetrievalResult:
    """Structured retrieval output including retrieved chunks and source summary."""

    query: str
    chunks: tuple[RetrievedChunk, ...]
    total_candidates_evaluated: int

    @property
    def has_relevant_context(self) -> bool:
        """Whether at least one chunk passed relevance filtering."""
        return len(self.chunks) > 0

    @property
    def source_filenames(self) -> list[str]:
        """Ordered unique list of referenced source filenames."""
        return list(dict.fromkeys(chunk.filename for chunk in self.chunks))

    @property
    def document_ids(self) -> list[str]:
        """Ordered unique list of referenced document IDs."""
        return list(dict.fromkeys(chunk.document_id for chunk in self.chunks))


class SemanticRetriever:
    """Retrieves and filters relevant document chunks for single and multi-doc queries."""

    def __init__(
        self,
        embedding_generator: GeminiEmbeddingGenerator,
        chroma_manager: ChromaManager,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.embedding_generator = embedding_generator
        self.chroma_manager = chroma_manager

    @staticmethod
    def preprocess_query(query: str) -> str:
        """Normalize user query whitespace and reject empty queries."""
        cleaned = " ".join((query or "").split())
        if not cleaned:
            raise ValueError("Search query cannot be empty.")
        return cleaned

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        score_threshold: float | None = None,
        document_ids: Sequence[str] | None = None,
        max_per_document: int | None = None,
    ) -> RetrievalResult:
        """Search ChromaDB and apply hybrid similarity + keyword relevance filtering."""
        cleaned_query = self.preprocess_query(query)
        effective_k = top_k if top_k is not None else self.settings.retrieval_top_k
        threshold = (
            score_threshold
            if score_threshold is not None
            else self.settings.relevance_score_threshold
        )
        if effective_k <= 0:
            raise ValueError(f"top_k must be positive, got {effective_k}.")

        if self.chroma_manager.count() == 0:
            return RetrievalResult(query=cleaned_query, chunks=(), total_candidates_evaluated=0)

        query_vector = self.embedding_generator.embed_query(cleaned_query)
        candidate_k = max(effective_k * 3, effective_k)
        candidates: list[VectorSearchRecord] = self.chroma_manager.query_similar(
            query_embedding=query_vector,
            top_k=candidate_k,
            document_ids=document_ids,
        )

        query_keywords = _extract_keywords(cleaned_query)
        filtered: list[RetrievedChunk] = []

        for record in candidates:
            sim = record.similarity_score
            if sim < threshold:
                continue

            overlap = _keyword_overlap_ratio(query_keywords, record.content)
            # Guard against borderline false positives when there is zero keyword overlap.
            strong_semantic_match = sim >= min(0.95, threshold + 0.15)
            if query_keywords and overlap == 0.0 and not strong_semantic_match:
                continue

            hybrid_score = (0.85 * sim) + (0.15 * overlap)
            meta = record.metadata
            raw_page = meta.get("page_number")
            page_number = int(raw_page) if raw_page is not None else None

            filtered.append(
                RetrievedChunk(
                    chunk_id=record.chunk_id,
                    document_id=str(meta.get("document_id", "")),
                    filename=str(meta.get("filename", "Unknown")),
                    file_type=str(meta.get("file_type", "")),
                    location=str(meta.get("location", "Document")),
                    content=record.content,
                    excerpt=_make_excerpt(record.content),
                    similarity_score=sim,
                    relevance_score=hybrid_score,
                    page_number=page_number,
                )
            )

        filtered.sort(key=lambda c: c.relevance_score, reverse=True)

        if max_per_document is not None and max_per_document > 0:
            balanced: list[RetrievedChunk] = []
            counts: dict[str, int] = {}
            for chunk in filtered:
                doc_count = counts.get(chunk.document_id, 0)
                if doc_count >= max_per_document:
                    continue
                counts[chunk.document_id] = doc_count + 1
                balanced.append(chunk)
                if len(balanced) >= effective_k:
                    break
            selected = tuple(balanced)
        else:
            selected = tuple(filtered[:effective_k])

        return RetrievalResult(
            query=cleaned_query,
            chunks=selected,
            total_candidates_evaluated=len(candidates),
        )
