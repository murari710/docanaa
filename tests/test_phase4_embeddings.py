"""Phase 4 tests: Gemini embedding generation, batching, retries, caching, and error handling."""

from types import SimpleNamespace

import pytest

from config.settings import Settings
from document_processing import DocumentChunk
from embeddings import (
    EmbeddingError,
    EmbeddingRateLimitError,
    EmbeddingValidationError,
    GeminiEmbeddingGenerator,
    MissingAPIKeyError,
)


class _FakeEmbeddingModels:
    """Mock for client.models.embed_content."""

    def __init__(self, dimension: int = 4, side_effects: list[Exception] | None = None) -> None:
        self.dimension = dimension
        self.side_effects = list(side_effects or [])
        self.calls: list[dict] = []

    def embed_content(self, model: str, contents: list[str], config: object) -> SimpleNamespace:
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        if self.side_effects:
            effect = self.side_effects.pop(0)
            if isinstance(effect, Exception):
                raise effect

        embeddings = [
            SimpleNamespace(values=[float(i + 1) / 10.0 for i in range(self.dimension)])
            for _ in contents
        ]
        return SimpleNamespace(embeddings=embeddings)


def _make_fake_client(dimension: int = 4, side_effects: list[Exception] | None = None) -> SimpleNamespace:
    return SimpleNamespace(models=_FakeEmbeddingModels(dimension=dimension, side_effects=side_effects))


def _make_settings(api_key: str = "fake-key", max_retries: int = 2) -> Settings:
    return Settings(gemini_api_key=api_key, gemini_max_retries=max_retries)


def test_missing_api_key_raises_clear_error() -> None:
    """Missing GEMINI_API_KEY should raise MissingAPIKeyError without exposing secrets."""
    generator = GeminiEmbeddingGenerator(settings=_make_settings(api_key=""))
    with pytest.raises(MissingAPIKeyError, match="GEMINI_API_KEY"):
        generator.embed_query("What is RAG?")


def test_embed_query_and_documents_consistent_dimensions() -> None:
    """Query and document embeddings should share consistent vector dimensions."""
    fake_client = _make_fake_client(dimension=8)
    generator = GeminiEmbeddingGenerator(settings=_make_settings(), client=fake_client)

    q_vec = generator.embed_query("Explain semantic search.")
    doc_vecs = generator.embed_documents(["Chunk one", "Chunk two"])

    assert len(q_vec) == 8
    assert len(doc_vecs) == 2
    assert all(len(v) == 8 for v in doc_vecs)
    assert generator.expected_dimension == 8


def test_batch_processing_and_deduplication_cache() -> None:
    """Batching should split large lists and cache duplicate strings."""
    fake_client = _make_fake_client(dimension=4)
    generator = GeminiEmbeddingGenerator(
        settings=_make_settings(),
        client=fake_client,
        batch_size=2,
    )

    vectors = generator.embed_documents(["alpha", "beta", "alpha", "gamma", "delta"])

    assert len(vectors) == 5
    # Unique items = ["alpha", "beta", "gamma", "delta"] -> 2 batches of size 2
    assert len(fake_client.models.calls) == 2
    assert fake_client.models.calls[0]["contents"] == ["alpha", "beta"]
    assert fake_client.models.calls[1]["contents"] == ["gamma", "delta"]


def test_retry_succeeds_after_transient_rate_limit() -> None:
    """Transient 429 rate-limit errors should retry with backoff and succeed."""
    slept: list[float] = []
    fake_client = _make_fake_client(
        dimension=4,
        side_effects=[RuntimeError("429 RESOURCE_EXHAUSTED"), RuntimeError("503 unavailable")],
    )
    generator = GeminiEmbeddingGenerator(
        settings=_make_settings(max_retries=2),
        client=fake_client,
        sleep_fn=slept.append,
    )

    vec = generator.embed_query("Retry test query")

    assert len(vec) == 4
    assert len(fake_client.models.calls) == 3
    assert slept == [0.5, 1.0]


def test_exhausted_rate_limit_raises_rate_limit_error() -> None:
    """Exhausting retries on rate limit should raise EmbeddingRateLimitError."""
    fake_client = _make_fake_client(
        side_effects=[RuntimeError("429 rate limit"), RuntimeError("429 rate limit")]
    )
    generator = GeminiEmbeddingGenerator(
        settings=_make_settings(max_retries=1),
        client=fake_client,
        sleep_fn=lambda _: None,
    )

    with pytest.raises(EmbeddingRateLimitError):
        generator.embed_query("Rate limit test")


def test_inconsistent_dimension_raises_validation_error() -> None:
    """Vectors with changing dimensions across calls must raise EmbeddingValidationError."""
    class _MismatchModels:
        def __init__(self) -> None:
            self.call_num = 0

        def embed_content(self, model: str, contents: list[str], config: object) -> SimpleNamespace:
            self.call_num += 1
            dim = 4 if self.call_num == 1 else 6
            return SimpleNamespace(embeddings=[SimpleNamespace(values=[0.1] * dim) for _ in contents])

    generator = GeminiEmbeddingGenerator(
        settings=_make_settings(),
        client=SimpleNamespace(models=_MismatchModels()),
    )
    generator.embed_query("First query sets dim 4")

    with pytest.raises(EmbeddingValidationError, match="Inconsistent embedding dimension"):
        generator.embed_query("Second query returns dim 6")


def test_empty_inputs_handled_safely() -> None:
    """Empty document list returns []; blank query or blank document text fails cleanly."""
    fake_client = _make_fake_client()
    generator = GeminiEmbeddingGenerator(settings=_make_settings(), client=fake_client)

    assert generator.embed_documents([]) == []
    assert generator.embed_chunks([]) == []

    with pytest.raises(EmbeddingValidationError):
        generator.embed_query("   ")

    with pytest.raises(EmbeddingValidationError):
        generator.embed_documents(["valid", "   "])


def test_embed_chunks_and_general_api_error() -> None:
    """embed_chunks extracts chunk content; non-retryable API errors raise EmbeddingError."""
    fake_client = _make_fake_client(dimension=3)
    generator = GeminiEmbeddingGenerator(settings=_make_settings(), client=fake_client)
    chunk = DocumentChunk(
        chunk_id="doc1::chunk_0",
        document_id="doc1",
        filename="sample.txt",
        file_type="txt",
        upload_timestamp="2026-12-09T00:00:00+00:00",
        content="Chunk content",
        chunk_index=0,
        location="Document (TXT)",
    )
    vecs = generator.embed_chunks([chunk])
    assert len(vecs) == 1 and len(vecs[0]) == 3

    failing_client = _make_fake_client(side_effects=[ValueError("Invalid argument")])
    failing_gen = GeminiEmbeddingGenerator(
        settings=_make_settings(max_retries=0),
        client=failing_client,
    )
    with pytest.raises(EmbeddingError):
        failing_gen.embed_query("Trigger non-retryable failure")
