"""Google Gemini embedding generation with batching, retries, and dimension validation."""

import hashlib
import logging
import time
from typing import Any, Callable, Sequence

from config.gemini_client import (
    GeminiAPIError,
    GeminiClient,
    GeminiMissingAPIKeyError,
    GeminiRateLimitError,
)
from config.settings import Settings, get_settings
from document_processing.chunker import DocumentChunk

logger = logging.getLogger(__name__)


class EmbeddingError(GeminiAPIError):
    """Base exception for embedding generation failures."""


class MissingAPIKeyError(EmbeddingError, GeminiMissingAPIKeyError):
    """Raised when GEMINI_API_KEY is missing or empty."""


class EmbeddingRateLimitError(EmbeddingError, GeminiRateLimitError):
    """Raised when the Gemini embedding API rejects requests due to rate limits."""


class EmbeddingValidationError(EmbeddingError):
    """Raised when input text or returned embedding vectors fail validation."""


class GeminiEmbeddingGenerator:
    """Generates semantic vector embeddings using the centralized Gemini client."""

    def __init__(
        self,
        settings: Settings | None = None,
        client: Any | None = None,
        batch_size: int = 50,
        sleep_fn: Callable[[float], None] = time.sleep,
        gemini_client: GeminiClient | None = None,
    ) -> None:
        if batch_size <= 0:
            raise ValueError(f"batch_size must be positive, got {batch_size}.")
        self.settings = settings or get_settings()
        self.model_name = self.settings.gemini_embedding_model
        self.batch_size = batch_size
        self._gemini_client = gemini_client or GeminiClient(
            settings=self.settings,
            client=client,
            sleep_fn=sleep_fn,
        )
        self._expected_dimension: int | None = None
        self._cache: dict[tuple[str, str], list[float]] = {}

    @property
    def expected_dimension(self) -> int | None:
        """Vector dimension observed from successful embedding responses."""
        return self._expected_dimension

    @staticmethod
    def _cache_key(task_type: str, text: str) -> tuple[str, str]:
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return (task_type, digest)

    def _validate_vectors(
        self,
        vectors: Sequence[Sequence[float]],
        expected_count: int,
    ) -> list[list[float]]:
        """Validate embedding vector count, non-emptiness, and dimension consistency."""
        if len(vectors) != expected_count:
            raise EmbeddingValidationError(
                f"Expected {expected_count} embeddings from Gemini API, got {len(vectors)}."
            )

        validated: list[list[float]] = []
        for idx, vec in enumerate(vectors):
            float_vec = [float(v) for v in vec]
            if not float_vec:
                raise EmbeddingValidationError(f"Embedding at index {idx} is empty.")
            dim = len(float_vec)
            if self._expected_dimension is None:
                self._expected_dimension = dim
            elif dim != self._expected_dimension:
                raise EmbeddingValidationError(
                    f"Inconsistent embedding dimension at index {idx}: "
                    f"expected {self._expected_dimension}, got {dim}."
                )
            validated.append(float_vec)
        return validated

    def _call_embed_api(self, texts: list[str], task_type: str) -> list[list[float]]:
        """Invoke the Gemini embeddings endpoint via the centralized GeminiClient."""
        def _invoke(client: Any) -> list[list[float]]:
            from google.genai import types

            response = client.models.embed_content(
                model=self.model_name,
                contents=texts,
                config=types.EmbedContentConfig(task_type=task_type),
            )
            raw_embeddings = getattr(response, "embeddings", None) or []
            vectors = [list(getattr(item, "values", []) or []) for item in raw_embeddings]
            return self._validate_vectors(vectors, expected_count=len(texts))

        try:
            return self._gemini_client.execute_with_retry(
                _invoke,
                operation_name="embedding generation",
            )
        except GeminiMissingAPIKeyError as exc:
            raise MissingAPIKeyError(str(exc)) from exc
        except GeminiRateLimitError as exc:
            raise EmbeddingRateLimitError(str(exc)) from exc
        except EmbeddingValidationError:
            raise
        except GeminiAPIError as exc:
            raise EmbeddingError(str(exc)) from exc

    def embed_query(self, query: str) -> list[float]:
        """Generate a single embedding vector for a user search query."""
        cleaned = (query or "").strip()
        if not cleaned:
            raise EmbeddingValidationError("Query text for embedding cannot be empty.")

        key = self._cache_key("RETRIEVAL_QUERY", cleaned)
        if key in self._cache:
            return list(self._cache[key])

        vector = self._call_embed_api([cleaned], task_type="RETRIEVAL_QUERY")[0]
        self._cache[key] = list(vector)
        return vector

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        """Generate embeddings for multiple document texts using batching and caching."""
        if not texts:
            return []

        cleaned_texts: list[str] = []
        for idx, text in enumerate(texts):
            cleaned = (text or "").strip()
            if not cleaned:
                raise EmbeddingValidationError(
                    f"Document text at index {idx} is empty and cannot be embedded."
                )
            cleaned_texts.append(cleaned)

        results: dict[int, list[float]] = {}
        pending_texts: list[str] = []
        seen_pending: dict[tuple[str, str], list[int]] = {}

        for idx, text in enumerate(cleaned_texts):
            key = self._cache_key("RETRIEVAL_DOCUMENT", text)
            if key in self._cache:
                results[idx] = list(self._cache[key])
            elif key in seen_pending:
                seen_pending[key].append(idx)
            else:
                seen_pending[key] = [idx]
                pending_texts.append(text)

        for start in range(0, len(pending_texts), self.batch_size):
            batch_texts = pending_texts[start : start + self.batch_size]
            batch_vectors = self._call_embed_api(batch_texts, task_type="RETRIEVAL_DOCUMENT")

            for text, vector in zip(batch_texts, batch_vectors):
                key = self._cache_key("RETRIEVAL_DOCUMENT", text)
                self._cache[key] = list(vector)
                for target_idx in seen_pending[key]:
                    results[target_idx] = list(vector)

        return [results[i] for i in range(len(cleaned_texts))]

    def embed_chunks(self, chunks: Sequence[DocumentChunk]) -> list[list[float]]:
        """Generate embeddings for a sequence of DocumentChunk objects."""
        if not chunks:
            return []
        return self.embed_documents([chunk.content for chunk in chunks])
