"""High-level application service orchestrating ingestion, RAG, memory, summarization, and export."""

from dataclasses import asdict
import logging
from pathlib import Path
from typing import Any, Iterator, Sequence

from config.gemini_client import GeminiAPIError, GeminiClient
from config.settings import Settings, get_settings
from database.db_manager import ConversationRecord, DatabaseManager, DocumentRecord, MessageRecord
from document_processing import (
    DocumentChunker,
    DocumentManager,
    ExtractedDocument,
    FailedUpload,
)
from embeddings.embedding_generator import GeminiEmbeddingGenerator
from memory.conversation_manager import ConversationManager, ConversationNotFoundError
from rag.exporter import export_answer_to_pdf, export_answer_to_txt
from rag.prompt_templates import (
    SYSTEM_INSTRUCTION,
    UNANSWERABLE_FALLBACK_MESSAGE,
    AnswerStyle,
    build_rag_prompt,
)
from rag.rag_pipeline import RAGAnswer, RAGPipeline
from rag.retriever import SemanticRetriever
from summarization.summarizer import DocumentSummarizer, DocumentSummary
from vector_store.chroma_manager import ChromaManager

logger = logging.getLogger(__name__)


class DocumentAssistantService:
    """Clean backend facade consumed by CLI, tests, and FastAPI endpoints."""

    def __init__(
        self,
        settings: Settings | None = None,
        gemini_client: GeminiClient | None = None,
        chroma_manager: ChromaManager | None = None,
        db_manager: DatabaseManager | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.settings.ensure_directories()

        self.gemini_client = gemini_client or GeminiClient(settings=self.settings)
        self.embedder = GeminiEmbeddingGenerator(
            settings=self.settings,
            gemini_client=self.gemini_client,
        )
        self.chroma = chroma_manager or ChromaManager(settings=self.settings)
        self.db = db_manager or DatabaseManager(settings=self.settings)

        known_hashes = self.chroma.get_known_hashes() | {
            rec.file_hash for rec in self.db.list_document_records()
        }
        self.document_manager = DocumentManager(
            settings=self.settings,
            known_hashes=known_hashes,
        )
        self.chunker = DocumentChunker(settings=self.settings)
        self.retriever = SemanticRetriever(
            embedding_generator=self.embedder,
            chroma_manager=self.chroma,
            settings=self.settings,
        )
        self.rag_pipeline = RAGPipeline(
            retriever=self.retriever,
            gemini_client=self.gemini_client,
            settings=self.settings,
        )
        self.conversations = ConversationManager(db_manager=self.db)
        self.summarizer = DocumentSummarizer(
            chroma_manager=self.chroma,
            gemini_client=self.gemini_client,
            settings=self.settings,
        )

    # --- Health & Dashboard Stats ---

    def get_health(self) -> dict[str, Any]:
        """Return non-sensitive runtime status for UI health checks."""
        return {
            "status": "ok",
            "app_name": self.settings.app_name,
            "app_version": self.settings.app_version,
            "gemini_configured": self.settings.has_gemini_api_key,
            "llm_model": self.settings.gemini_llm_model,
            "embedding_model": self.settings.gemini_embedding_model,
        }

    def get_stats(self) -> dict[str, Any]:
        """Return aggregated dashboard counts across documents, vectors, and conversations."""
        docs = self.list_documents()
        conversations = self.conversations.list_conversations()
        total_messages = sum(
            len(self.db.get_messages(conv.conversation_id))
            for conv in conversations
        )
        return {
            "total_documents": len(docs),
            "total_chunks": self.chroma.count(),
            "total_conversations": len(conversations),
            "total_messages": total_messages,
            "gemini_configured": self.settings.has_gemini_api_key,
        }

    # --- Document Ingestion & Management ---

    def _cleanup_failed_extraction(self, extracted: ExtractedDocument) -> None:
        """Roll back stored file and hash if indexing fails after extraction."""
        self.document_manager.unregister_hash(extracted.file_hash)
        stored = Path(extracted.stored_path)
        if stored.exists():
            stored.unlink(missing_ok=True)

    def upload_documents(self, files: Sequence[tuple[str, bytes]]) -> dict[str, Any]:
        """Validate, extract, chunk, embed, and index one or more uploaded files."""
        batch = self.document_manager.process_multiple(files)
        indexed_docs: list[dict[str, Any]] = []
        failed: list[FailedUpload] = list(batch.failed)

        for extracted in batch.succeeded:
            try:
                chunks = self.chunker.chunk_document(extracted)
                if not chunks:
                    raise ValueError(f"Document '{extracted.filename}' produced no usable text chunks.")
                vectors = self.embedder.embed_chunks(chunks)
                self.chroma.add_chunks(chunks, vectors, file_hash=extracted.file_hash)

                record = DocumentRecord(
                    document_id=extracted.document_id,
                    filename=extracted.filename,
                    file_type=extracted.file_type,
                    file_hash=extracted.file_hash,
                    file_size_bytes=extracted.file_size_bytes,
                    total_pages=extracted.total_pages,
                    chunk_count=len(chunks),
                    stored_path=extracted.stored_path,
                    upload_timestamp=extracted.upload_timestamp,
                )
                self.db.save_document_record(record)
                indexed_docs.append(asdict(record))
            except Exception as exc:
                self._cleanup_failed_extraction(extracted)
                logger.warning("Indexing failed for '%s': %s", extracted.filename, exc)
                failed.append(
                    FailedUpload(
                        filename=extracted.filename,
                        reason=str(exc),
                        error_type=type(exc).__name__,
                    )
                )

        return {
            "succeeded": indexed_docs,
            "duplicates": [asdict(item) for item in batch.duplicates],
            "failed": [asdict(item) for item in failed],
        }

    def list_documents(self) -> list[dict[str, Any]]:
        """Return uploaded document records, synced with ChromaDB metadata."""
        db_docs = self.db.list_document_records()
        if db_docs:
            return [asdict(doc) for doc in db_docs]
        chroma_docs = self.chroma.list_documents()
        return [
            {
                "document_id": d.document_id,
                "filename": d.filename,
                "file_type": d.file_type,
                "file_hash": d.file_hash or "",
                "file_size_bytes": 0,
                "total_pages": None,
                "chunk_count": d.chunk_count,
                "stored_path": "",
                "upload_timestamp": d.upload_timestamp,
            }
            for d in chroma_docs
        ]

    def delete_document(self, document_id: str) -> bool:
        """Delete a document from ChromaDB, SQLite metadata, hash registry, and disk."""
        record = self.db.get_document_record(document_id)
        removed_chunks = self.chroma.delete_document(document_id)
        removed_db = self.db.delete_document_record(document_id)

        if record is not None:
            self.document_manager.unregister_hash(record.file_hash)
            stored = Path(record.stored_path)
            if stored.exists():
                stored.unlink(missing_ok=True)

        return removed_chunks > 0 or removed_db

    # --- Conversations ---

    def create_conversation(self, title: str = "New Conversation") -> dict[str, Any]:
        """Create a new independent conversation."""
        return asdict(self.conversations.create_conversation(title=title))

    def list_conversations(self) -> list[dict[str, Any]]:
        """List all persisted conversations with message counts and previews."""
        items: list[dict[str, Any]] = []
        for conv in self.conversations.list_conversations():
            messages = self.db.get_messages(conv.conversation_id)
            preview = messages[-1].content[:140] if messages else ""
            data = asdict(conv)
            data["message_count"] = len(messages)
            data["last_message_preview"] = preview
            items.append(data)
        return items

    def rename_conversation(self, conversation_id: str, new_title: str) -> dict[str, Any]:
        """Rename an existing conversation."""
        return asdict(self.conversations.rename_conversation(conversation_id, new_title))

    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation and all of its messages."""
        return self.conversations.delete_conversation(conversation_id)

    def get_conversation_messages(self, conversation_id: str) -> list[dict[str, Any]]:
        """Return chronological messages for a single conversation."""
        return [asdict(msg) for msg in self.conversations.get_history(conversation_id)]

    # --- RAG Question Answering (Sync & Live SSE Stages) ---

    def ask_question(
        self,
        conversation_id: str,
        question: str,
        document_ids: Sequence[str] | None = None,
        answer_style: AnswerStyle | None = None,
    ) -> dict[str, Any]:
        """Persist user question, run grounded RAG, persist assistant answer, and return payload."""
        self.conversations.get_conversation(conversation_id)
        prompt_history = self.conversations.get_prompt_history(conversation_id)
        user_msg = self.conversations.add_user_message(conversation_id, question.strip())

        rag_result: RAGAnswer = self.rag_pipeline.answer_question(
            question=question,
            document_ids=document_ids,
            conversation_history=prompt_history,
            answer_style=answer_style,
        )

        # Auto-title new conversations from the first user prompt if still generic.
        conv = self.conversations.get_conversation(conversation_id)
        if conv.title == "New Conversation":
            auto_title = question.strip()[:52] + ("..." if len(question.strip()) > 52 else "")
            self.conversations.rename_conversation(conversation_id, auto_title)

        assistant_msg = self.conversations.add_assistant_message(
            conversation_id=conversation_id,
            content=rag_result.answer,
            sources=rag_result.citations,
        )
        return {
            "conversation_id": conversation_id,
            "user_message": asdict(user_msg),
            "assistant_message": asdict(assistant_msg),
            "grounded": rag_result.grounded,
            "answer_style": rag_result.answer_style,
            "source_filenames": rag_result.source_filenames,
        }

    def stream_chat_events(
        self,
        conversation_id: str,
        question: str,
        document_ids: Sequence[str] | None = None,
        answer_style: AnswerStyle | None = None,
        skip_user_save: bool = False,
    ) -> Iterator[dict[str, Any]]:
        """Yield real backend processing stage events for live UI visualization."""
        try:
            cleaned_question = self.retriever.preprocess_query(question)
            conv: ConversationRecord = self.conversations.get_conversation(conversation_id)
            prompt_history = self.conversations.get_prompt_history(conversation_id)

            user_msg: MessageRecord | None = None
            if not skip_user_save:
                user_msg = self.conversations.add_user_message(conversation_id, cleaned_question)
                if conv.title == "New Conversation":
                    auto_title = cleaned_question[:52] + ("..." if len(cleaned_question) > 52 else "")
                    self.conversations.rename_conversation(conversation_id, auto_title)

            yield {
                "stage": "query_received",
                "conversation_id": conversation_id,
                "user_message": asdict(user_msg) if user_msg else None,
            }

            yield {
                "stage": "searching_knowledge",
                "message": "Embedding query and searching vector database...",
            }

            retrieval = self.retriever.retrieve(
                query=cleaned_question,
                document_ids=document_ids,
            )

            yield {
                "stage": "retrieving_passages",
                "passage_count": len(retrieval.chunks),
                "source_filenames": retrieval.source_filenames,
            }

            if not retrieval.has_relevant_context:
                assistant_msg = self.conversations.add_assistant_message(
                    conversation_id=conversation_id,
                    content=UNANSWERABLE_FALLBACK_MESSAGE,
                    sources=[],
                )
                yield {
                    "stage": "answer_ready",
                    "conversation_id": conversation_id,
                    "assistant_message": asdict(assistant_msg),
                    "grounded": False,
                    "answer_style": answer_style or "concise",
                    "source_filenames": [],
                }
                return

            yield {
                "stage": "generating_response",
                "message": "Synthesizing grounded response with Gemini...",
            }

            prompt, selected_style = build_rag_prompt(
                question=cleaned_question,
                chunks=retrieval.chunks,
                answer_style=answer_style,
                conversation_history=prompt_history,
            )

            answer_text = self.gemini_client.generate_text(
                prompt=prompt,
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.2,
            )
            citations = [chunk.to_citation() for chunk in retrieval.chunks]
            assistant_msg = self.conversations.add_assistant_message(
                conversation_id=conversation_id,
                content=answer_text,
                sources=citations,
            )

            yield {
                "stage": "answer_ready",
                "conversation_id": conversation_id,
                "assistant_message": asdict(assistant_msg),
                "grounded": True,
                "answer_style": selected_style,
                "source_filenames": retrieval.source_filenames,
            }

        except (ConversationNotFoundError, ValueError, GeminiAPIError) as exc:
            yield {"stage": "error", "message": str(exc)}
        except Exception as exc:
            logger.exception("Unexpected error during streamed chat")
            yield {"stage": "error", "message": f"Unexpected processing error: {exc}"}

    def get_last_user_question(self, conversation_id: str) -> str:
        """Return the most recent user question in a conversation for regeneration."""
        messages = self.conversations.get_history(conversation_id)
        for msg in reversed(messages):
            if msg.role == "user":
                return msg.content
        raise ValueError("No previous user question found in this conversation.")

    # --- Summarization & Export ---

    def summarize_documents(self, document_ids: Sequence[str]) -> dict[str, Any]:
        """Generate structured summary across one or multiple indexed documents."""
        summary: DocumentSummary = self.summarizer.summarize_multiple_documents(document_ids)
        return asdict(summary)

    @staticmethod
    def export_answer(
        question: str,
        answer: str,
        sources: Sequence[dict[str, Any]] | None = None,
        fmt: str = "txt",
    ) -> bytes:
        """Export an answer or summary in TXT or PDF format."""
        normalized_fmt = fmt.lower().strip()
        if normalized_fmt == "pdf":
            return export_answer_to_pdf(question=question, answer=answer, sources=sources)
        if normalized_fmt == "txt":
            return export_answer_to_txt(question=question, answer=answer, sources=sources)
        raise ValueError(f"Unsupported export format '{fmt}'. Expected 'txt' or 'pdf'.")
