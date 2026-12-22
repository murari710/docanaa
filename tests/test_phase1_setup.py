"""Phase 1 setup, structure, configuration, and import verification tests."""

import importlib
from pathlib import Path

import pytest

from config.settings import BASE_DIR, Settings, get_settings
import main as app_main


EXPECTED_MODULES = [
    "config",
    "config.settings",
    "document_processing",
    "document_processing.pdf_processor",
    "document_processing.docx_processor",
    "document_processing.txt_processor",
    "embeddings",
    "embeddings.embedding_generator",
    "vector_store",
    "vector_store.chroma_manager",
    "rag",
    "rag.retriever",
    "rag.rag_pipeline",
    "rag.prompt_templates",
    "memory",
    "memory.conversation_manager",
    "database",
    "database.db_manager",
    "summarization",
    "summarization.summarizer",
    "ui",
    "main",
]

EXPECTED_DIRECTORIES = [
    "document_processing",
    "embeddings",
    "vector_store",
    "rag",
    "memory",
    "database",
    "summarization",
    "config",
    "ui",
    "tests",
    "data/uploads",
    "data/chroma_db",
]


@pytest.mark.parametrize("module_name", EXPECTED_MODULES)
def test_project_modules_importable(module_name: str) -> None:
    """Every Phase 1 package and module should import cleanly."""
    module = importlib.import_module(module_name)
    assert module is not None


@pytest.mark.parametrize("relative_dir", EXPECTED_DIRECTORIES)
def test_expected_directories_exist(relative_dir: str) -> None:
    """All architectural directories from Phase 1 must exist."""
    target_dir = BASE_DIR / relative_dir
    assert target_dir.is_dir(), f"Expected directory missing: {target_dir}"


def test_required_root_files_exist() -> None:
    """Core root configuration and documentation files must exist."""
    for filename in ("main.py", "requirements.txt", ".env.example", ".gitignore", "README.md"):
        assert (BASE_DIR / filename).is_file(), f"Missing root file: {filename}"


def test_settings_hides_api_key_in_repr_and_summary(monkeypatch: pytest.MonkeyPatch) -> None:
    """API keys must never appear in object repr or safe configuration summaries."""
    secret = "test-secret-api-key-12345"
    monkeypatch.setenv("GEMINI_API_KEY", secret)
    settings = get_settings()

    assert settings.has_gemini_api_key is True
    assert secret not in repr(settings)

    summary = settings.safe_summary()
    assert summary["gemini_api_key_status"] == "configured"
    assert secret not in str(summary)


def test_settings_invalid_integer_env_raises_value_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Invalid integer environment variables should fail clearly."""
    monkeypatch.setenv("CHUNK_SIZE", "not-an-integer")
    with pytest.raises(ValueError, match="CHUNK_SIZE"):
        get_settings()


def test_ensure_directories_creates_paths(tmp_path: Path) -> None:
    """ensure_directories should create runtime directories cleanly."""
    custom_settings = Settings(
        base_dir=tmp_path,
        data_dir=tmp_path / "data",
        uploads_dir=tmp_path / "data" / "uploads",
        chroma_db_dir=tmp_path / "data" / "chroma_db",
        sqlite_db_path=tmp_path / "data" / "nested" / "assistant.db",
    )
    custom_settings.ensure_directories()

    assert custom_settings.uploads_dir.is_dir()
    assert custom_settings.chroma_db_dir.is_dir()
    assert custom_settings.sqlite_db_path.parent.is_dir()


def test_main_entry_point_runs_cleanly(capsys: pytest.CaptureFixture[str]) -> None:
    """The Phase 1 entry point should initialize and exit with status 0."""
    exit_code = app_main.main()
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "AI-Powered Document Intelligence Assistant" in captured.out
    assert "Phase 1 foundation is initialized and ready." in captured.out
