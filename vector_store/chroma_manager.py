"""Persistent ChromaDB vector database management for document chunks."""

from dataclasses import dataclass
import logging
from pathlib import Path
from typing import Any, Sequence

from config.settings import Settings, get_settings
from document_processing.chunker import DocumentChunk

logger = logging.getLogger(__name__)

_REQUIRED_METADATA_KEYS = ("document_id", "filename", "file_type", "upload_timestamp", "location")


class VectorStoreError(Exception):
    """Base exception for ChromaDB vector store operations."""


class IncompatibleEmbeddingConfigError(VectorStoreError):
    """Raised when an existing collection uses an incompatible embedding model or dimension."""


@dataclass(frozen=True)
class StoredDocumentInfo:
    """Summary metadata for a document stored in ChromaDB."""

    document_id: str
    filename: str
    file_type: str
    upload_timestamp: str
    chunk_count: int
    file_hash: str | None = None


@dataclass(frozen=True)
class VectorSearchRecord:
    """Raw search result returned by ChromaDB similarity query."""

    chunk_id: str
    content: str
    metadata: dict[str, Any]
    distance: float
    similarity_score: float


class ChromaManager:
    """Manages persistent ChromaDB storage, metadata integrity, and vector queries."""

    def __init__(
        self,
        settings: Settings | None = None,
        persist_directory: Path | str | None = None,
        collection_name: str | None = None,
        embedding_model: str | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.persist_directory = Path(persist_directory or self.settings.chroma_db_dir)
        self.collection_name = collection_name or self.settings.chroma_collection_name
        self.embedding_model = embedding_model or self.settings.gemini_embedding_model

        self.persist_directory.mkdir(parents=True, exist_ok=True)

        import chromadb
        from chromadb.config import Settings as ChromaSettings

        self._client = chromadb.PersistentClient(
            path=str(self.persist_directory),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._get_or_create_validated_collection()

    def _get_or_create_validated_collection(self) -> Any:
        """Open or create the collection and verify embedding model compatibility."""
        collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={
                "hnsw:space": "cosine",
                "embedding_model": self.embedding_model,
            },
        )
        col_meta = collection.metadata or {}
        existing_model = col_meta.get("embedding_model")
        if existing_model and existing_model != self.embedding_model and collection.count() > 0:
            raise IncompatibleEmbeddingConfigError(
                f"Collection '{self.collection_name}' was indexed with embedding model "
                f"'{existing_model}', which is incompatible with configured model "
                f"'{self.embedding_model}'. Use a separate collection or re-index documents."
            )
        return collection

    def count(self) -> int:
        """Return total number of stored chunks in the collection."""
        return int(self._collection.count())

    def add_chunks(
        self,
        chunks: Sequence[DocumentChunk],
        embeddings: Sequence[Sequence[float]],
        file_hash: str | None = None,
        skip_existing: bool = True,
    ) -> int:
        """Store document chunks and their embeddings with validated source metadata.

        Returns:
            Number of chunks newly added to ChromaDB.
        """
        if not chunks:
            return 0
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"Mismatch between chunks ({len(chunks)}) and embeddings ({len(embeddings)})."
            )

        # Validate embedding dimension compatibility against existing collection items.
        first_dim = len(embeddings[0])
        if first_dim == 0:
            raise VectorStoreError("Embedding vectors cannot be empty.")
        for idx, vec in enumerate(embeddings):
            if len(vec) != first_dim:
                raise VectorStoreError(
                    f"Inconsistent embedding dimension at index {idx}: "
                    f"expected {first_dim}, got {len(vec)}."
                )

        if self._collection.count() > 0:
            sample = self._collection.peek(limit=1)
            sample_embeddings = sample.get("embeddings")
            if sample_embeddings is not None and len(sample_embeddings) > 0:
                existing_dim = len(sample_embeddings[0])
                if existing_dim != first_dim:
                    raise IncompatibleEmbeddingConfigError(
                        f"Existing collection '{self.collection_name}' uses {existing_dim}-dim "
                        f"vectors, cannot insert {first_dim}-dim vectors."
                    )

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []
        vectors: list[list[float]] = []

        candidate_ids = [chunk.chunk_id for chunk in chunks]
        existing_ids: set[str] = set()
        if skip_existing:
            existing_result = self._collection.get(ids=candidate_ids, include=[])
            existing_ids = set(existing_result.get("ids") or [])

        seen_in_batch: set[str] = set()
        for chunk, vector in zip(chunks, embeddings):
            if chunk.chunk_id in seen_in_batch or chunk.chunk_id in existing_ids:
                continue
            seen_in_batch.add(chunk.chunk_id)

            metadata = dict(chunk.to_metadata())
            for key in _REQUIRED_METADATA_KEYS:
                if not metadata.get(key):
                    raise VectorStoreError(
                        f"Chunk '{chunk.chunk_id}' is missing required metadata field '{key}'."
                    )
            if file_hash:
                metadata["file_hash"] = file_hash

            ids.append(chunk.chunk_id)
            documents.append(chunk.content)
            metadatas.append(metadata)
            vectors.append([float(v) for v in vector])

        if not ids:
            return 0

        self._collection.upsert(
            ids=ids,
            embeddings=vectors,
            documents=documents,
            metadatas=metadatas,
        )
        logger.info("Stored %d chunk(s) in Chroma collection '%s'.", len(ids), self.collection_name)
        return len(ids)

    def list_documents(self) -> list[StoredDocumentInfo]:
        """Return summary information for all indexed documents in the collection."""
        if self._collection.count() == 0:
            return []

        records = self._collection.get(include=["metadatas"])
        metadatas = records.get("metadatas") or []

        grouped: dict[str, dict[str, Any]] = {}
        for meta in metadatas:
            if not meta:
                continue
            doc_id = str(meta.get("document_id", ""))
            if not doc_id:
                continue
            if doc_id not in grouped:
                grouped[doc_id] = {
                    "document_id": doc_id,
                    "filename": str(meta.get("filename", "Unknown")),
                    "file_type": str(meta.get("file_type", "")),
                    "upload_timestamp": str(meta.get("upload_timestamp", "")),
                    "file_hash": meta.get("file_hash"),
                    "chunk_count": 0,
                }
            grouped[doc_id]["chunk_count"] += 1

        docs = [StoredDocumentInfo(**info) for info in grouped.values()]
        docs.sort(key=lambda d: d.upload_timestamp, reverse=True)
        return docs

    def get_known_hashes(self) -> set[str]:
        """Return set of all document SHA-256 hashes stored in ChromaDB metadata."""
        return {doc.file_hash for doc in self.list_documents() if doc.file_hash}

    def get_document_chunks(self, document_id: str) -> list[dict[str, Any]]:
        """Retrieve all stored chunk contents and metadata for a document in chunk order."""
        result = self._collection.get(
            where={"document_id": document_id},
            include=["documents", "metadatas"],
        )
        ids = result.get("ids") or []
        docs = result.get("documents") or []
        metas = result.get("metadatas") or []

        items = [
            {"chunk_id": cid, "content": text, "metadata": meta or {}}
            for cid, text, meta in zip(ids, docs, metas)
        ]
        items.sort(key=lambda item: int(item["metadata"].get("chunk_index", 0)))
        return items

    def delete_document(self, document_id: str) -> int:
        """Delete all chunks associated with a document_id.

        Returns:
            Number of chunks removed.
        """
        existing = self._collection.get(
            where={"document_id": document_id},
            include=[],
        )
        ids = existing.get("ids") or []
        if not ids:
            return 0
        self._collection.delete(where={"document_id": document_id})
        logger.info("Deleted %d chunk(s) for document_id=%s.", len(ids), document_id)
        return len(ids)

    def query_similar(
        self,
        query_embedding: Sequence[float],
        top_k: int = 5,
        document_ids: Sequence[str] | None = None,
    ) -> list[VectorSearchRecord]:
        """Find the top-k most semantically similar chunks in the collection."""
        total = self._collection.count()
        if total == 0:
            return []

        effective_k = min(max(1, top_k), total)
        where_filter: dict[str, Any] | None = None
        if document_ids:
            unique_ids = list(dict.fromkeys(document_ids))
            if len(unique_ids) == 1:
                where_filter = {"document_id": unique_ids[0]}
            else:
                where_filter = {"document_id": {"$in": unique_ids}}

        query_kwargs: dict[str, Any] = {
            "query_embeddings": [[float(v) for v in query_embedding]],
            "n_results": effective_k,
            "include": ["documents", "metadatas", "distances"],
        }
        if where_filter is not None:
            query_kwargs["where"] = where_filter

        raw = self._collection.query(**query_kwargs)
        ids_list = (raw.get("ids") or [[]])[0]
        docs_list = (raw.get("documents") or [[]])[0]
        metas_list = (raw.get("metadatas") or [[]])[0]
        distances_list = (raw.get("distances") or [[]])[0]

        records: list[VectorSearchRecord] = []
        for cid, text, meta, dist in zip(ids_list, docs_list, metas_list, distances_list):
            distance_val = float(dist)
            similarity = max(0.0, min(1.0, 1.0 - distance_val))
            records.append(
                VectorSearchRecord(
                    chunk_id=cid,
                    content=text,
                    metadata=dict(meta or {}),
                    distance=distance_val,
                    similarity_score=similarity,
                )
            )
        return records

    def reset_collection(self) -> None:
        """Delete and recreate the collection cleanly."""
        self._client.delete_collection(name=self.collection_name)
        self._collection = self._get_or_create_validated_collection()
