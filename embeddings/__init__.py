"""Embeddings package for generating semantic vectors with Gemini."""

from embeddings.embedding_generator import (
    EmbeddingError,
    EmbeddingRateLimitError,
    EmbeddingValidationError,
    GeminiEmbeddingGenerator,
    MissingAPIKeyError,
)

__all__ = [
    "EmbeddingError",
    "EmbeddingRateLimitError",
    "EmbeddingValidationError",
    "GeminiEmbeddingGenerator",
    "MissingAPIKeyError",
]
