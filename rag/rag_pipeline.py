"""Central Retrieval-Augmented Generation (RAG) pipeline."""

from dataclasses import dataclass
from typing import Any, Sequence

from config.gemini_client import GeminiClient
from config.settings import Settings, get_settings
from rag.prompt_templates import (
    SYSTEM_INSTRUCTION,
    UNANSWERABLE_FALLBACK_MESSAGE,
    AnswerStyle,
    build_rag_prompt,
)
from rag.retriever import RetrievalResult, RetrievedChunk, SemanticRetriever


@dataclass(frozen=True)
class RAGAnswer:
    """Structured response produced by the RAG pipeline."""

    question: str
    answer: str
    sources: tuple[RetrievedChunk, ...]
    source_filenames: list[str]
    document_ids: list[str]
    citations: list[dict[str, Any]]
    answer_style: str
    grounded: bool


class RAGPipeline:
    """Orchestrates query retrieval, prompt construction, and Gemini answer generation."""

    def __init__(
        self,
        retriever: SemanticRetriever,
        gemini_client: GeminiClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.retriever = retriever
        self.gemini_client = gemini_client or GeminiClient(settings=self.settings)

    def answer_question(
        self,
        question: str,
        top_k: int | None = None,
        score_threshold: float | None = None,
        document_ids: Sequence[str] | None = None,
        max_per_document: int | None = None,
        conversation_history: Sequence[dict[str, str]] | None = None,
        answer_style: AnswerStyle | None = None,
    ) -> RAGAnswer:
        """Retrieve relevant context and generate a grounded answer with source citations."""
        cleaned_question = self.retriever.preprocess_query(question)

        retrieval: RetrievalResult = self.retriever.retrieve(
            query=cleaned_question,
            top_k=top_k,
            score_threshold=score_threshold,
            document_ids=document_ids,
            max_per_document=max_per_document,
        )

        if not retrieval.has_relevant_context:
            return RAGAnswer(
                question=cleaned_question,
                answer=UNANSWERABLE_FALLBACK_MESSAGE,
                sources=(),
                source_filenames=[],
                document_ids=[],
                citations=[],
                answer_style=answer_style or "concise",
                grounded=False,
            )

        prompt, selected_style = build_rag_prompt(
            question=cleaned_question,
            chunks=retrieval.chunks,
            answer_style=answer_style,
            conversation_history=conversation_history,
        )

        generated_answer = self.gemini_client.generate_text(
            prompt=prompt,
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.2,
        )

        citations = [chunk.to_citation() for chunk in retrieval.chunks]
        return RAGAnswer(
            question=cleaned_question,
            answer=generated_answer,
            sources=retrieval.chunks,
            source_filenames=retrieval.source_filenames,
            document_ids=retrieval.document_ids,
            citations=citations,
            answer_style=selected_style,
            grounded=True,
        )
