"""Centralized configuration management for AI-Powered Document Intelligence Assistant."""

from dataclasses import dataclass, field
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _get_int_env(name: str, default: int) -> int:
    """Read an integer environment variable with a safe fallback."""
    raw_value = os.getenv(name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        return int(raw_value.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be an integer, got {raw_value!r}.") from exc


def _get_float_env(name: str, default: float) -> float:
    """Read a float environment variable with a safe fallback."""
    raw_value = os.getenv(name)
    if raw_value is None or not raw_value.strip():
        return default
    try:
        return float(raw_value.strip())
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be a float, got {raw_value!r}.") from exc


@dataclass(frozen=True)
class Settings:
    """Immutable application settings loaded from environment variables."""

    app_name: str = "AI-Powered Document Intelligence Assistant"
    app_version: str = "0.1.0"
    environment: str = field(default_factory=lambda: os.getenv("APP_ENV", "development").strip())
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").strip().upper())

    base_dir: Path = BASE_DIR
    data_dir: Path = BASE_DIR / "data"
    uploads_dir: Path = BASE_DIR / "data" / "uploads"
    chroma_db_dir: Path = BASE_DIR / "data" / "chroma_db"
    sqlite_db_path: Path = field(
        default_factory=lambda: Path(os.getenv("SQLITE_DB_PATH", str(BASE_DIR / "data" / "assistant.db")))
    )

    max_file_size_mb: int = field(default_factory=lambda: _get_int_env("MAX_FILE_SIZE_MB", 20))
    allowed_extensions: tuple[str, ...] = (".pdf", ".docx", ".txt")

    chunk_size: int = field(default_factory=lambda: _get_int_env("CHUNK_SIZE", 1000))
    chunk_overlap: int = field(default_factory=lambda: _get_int_env("CHUNK_OVERLAP", 200))

    gemini_api_key: str = field(default_factory=lambda: os.getenv("GEMINI_API_KEY", "").strip(), repr=False)
    gemini_embedding_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001").strip()
    )
    gemini_llm_model: str = field(
        default_factory=lambda: os.getenv("GEMINI_LLM_MODEL", "gemini-2.5-flash").strip()
    )
    gemini_timeout_seconds: int = field(default_factory=lambda: _get_int_env("GEMINI_TIMEOUT_SECONDS", 30))
    gemini_max_retries: int = field(default_factory=lambda: _get_int_env("GEMINI_MAX_RETRIES", 3))

    chroma_collection_name: str = field(
        default_factory=lambda: os.getenv("CHROMA_COLLECTION_NAME", "document_chunks").strip()
    )
    retrieval_top_k: int = field(default_factory=lambda: _get_int_env("RETRIEVAL_TOP_K", 5))
    relevance_score_threshold: float = field(
        default_factory=lambda: _get_float_env("RELEVANCE_SCORE_THRESHOLD", 0.35)
    )

    @property
    def max_file_size_bytes(self) -> int:
        """Maximum allowed upload size in bytes."""
        return self.max_file_size_mb * 1024 * 1024

    @property
    def has_gemini_api_key(self) -> bool:
        """Whether a non-empty Gemini API key is configured."""
        return bool(self.gemini_api_key)

    def ensure_directories(self) -> None:
        """Create required local storage directories if they do not exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_db_dir.mkdir(parents=True, exist_ok=True)
        self.sqlite_db_path.parent.mkdir(parents=True, exist_ok=True)

    def safe_summary(self) -> dict[str, str | int | float | tuple[str, ...]]:
        """Return non-sensitive configuration summary safe for display and logging."""
        return {
            "app_name": self.app_name,
            "app_version": self.app_version,
            "environment": self.environment,
            "log_level": self.log_level,
            "uploads_dir": str(self.uploads_dir),
            "chroma_db_dir": str(self.chroma_db_dir),
            "sqlite_db_path": str(self.sqlite_db_path),
            "max_file_size_mb": self.max_file_size_mb,
            "allowed_extensions": self.allowed_extensions,
            "chunk_size": self.chunk_size,
            "chunk_overlap": self.chunk_overlap,
            "gemini_api_key_status": "configured" if self.has_gemini_api_key else "not configured",
            "gemini_embedding_model": self.gemini_embedding_model,
            "gemini_llm_model": self.gemini_llm_model,
            "chroma_collection_name": self.chroma_collection_name,
            "retrieval_top_k": self.retrieval_top_k,
        }


def get_settings() -> Settings:
    """Create and return the application settings object."""
    return Settings()
