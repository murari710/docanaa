"""Vector store package for persistent ChromaDB storage and similarity queries."""

from vector_store.chroma_manager import (
    ChromaManager,
    IncompatibleEmbeddingConfigError,
    StoredDocumentInfo,
    VectorSearchRecord,
    VectorStoreError,
)

__all__ = [
    "ChromaManager",
    "IncompatibleEmbeddingConfigError",
    "StoredDocumentInfo",
    "VectorSearchRecord",
    "VectorStoreError",
]
