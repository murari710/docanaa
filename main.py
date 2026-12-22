"""Application entry point for AI-Powered Document Intelligence Assistant."""

import argparse
import logging
import sys

from config.settings import Settings, get_settings


def configure_logging(log_level: str) -> None:
    """Configure application-wide logging without exposing sensitive credentials."""
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric_level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def initialize_application() -> Settings:
    """Load application settings, configure logging, and ensure local storage exists."""
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.ensure_directories()
    return settings


def main(argv: list[str] | None = None) -> int:
    """Run startup diagnostics or launch the FastAPI backend server."""
    parser = argparse.ArgumentParser(description="AI-Powered Document Intelligence Assistant")
    parser.add_argument("--api", action="store_true", help="Start the FastAPI backend server.")
    parser.add_argument("--host", default="127.0.0.1", help="API host bind address.")
    parser.add_argument("--port", type=int, default=8000, help="API server port.")
    args = parser.parse_args(argv if argv is not None else [])

    logger = logging.getLogger(__name__)
    settings = initialize_application()
    summary = settings.safe_summary()

    logger.info("Initialized %s v%s (%s)", settings.app_name, settings.app_version, settings.environment)

    if args.api:
        import uvicorn

        uvicorn.run("api.server:app", host=args.host, port=args.port, reload=False)
        return 0

    print(f"{settings.app_name} v{settings.app_version}")
    print("-" * 50)
    print(f"Environment       : {summary['environment']}")
    print(f"Uploads directory : {summary['uploads_dir']}")
    print(f"ChromaDB directory: {summary['chroma_db_dir']}")
    print(f"SQLite DB path    : {summary['sqlite_db_path']}")
    print(f"Gemini API key    : {summary['gemini_api_key_status']}")
    print(f"LLM model         : {summary['gemini_llm_model']}")
    print(f"Embedding model   : {summary['gemini_embedding_model']}")
    print("Phase 1 foundation is initialized and ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
