"""SQLite database manager for persistent conversations, messages, and document records."""

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator

from config.settings import Settings, get_settings


class DatabaseError(Exception):
    """Raised when an SQLite persistence operation fails."""


@dataclass(frozen=True)
class ConversationRecord:
    """Represents a stored conversation thread."""

    conversation_id: str
    title: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class MessageRecord:
    """Represents a single persisted user or assistant message."""

    message_id: str
    conversation_id: str
    role: str
    content: str
    timestamp: str
    sources: list[dict[str, Any]]


@dataclass(frozen=True)
class DocumentRecord:
    """Represents persistent application metadata for an uploaded document."""

    document_id: str
    filename: str
    file_type: str
    file_hash: str
    file_size_bytes: int
    total_pages: int | None
    chunk_count: int
    stored_path: str
    upload_timestamp: str


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


class DatabaseManager:
    """Manages SQLite schema initialization and CRUD operations safely."""

    def __init__(
        self,
        db_path: Path | str | None = None,
        settings: Settings | None = None,
    ) -> None:
        cfg = settings or get_settings()
        self.db_path = Path(db_path or cfg.sqlite_db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_schema()

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a transactional SQLite connection with foreign keys enabled."""
        conn: sqlite3.Connection | None = None
        try:
            conn = sqlite3.connect(str(self.db_path), timeout=15.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            if conn is not None:
                conn.rollback()
            raise DatabaseError(f"Database operation failed: {exc}") from exc
        finally:
            if conn is not None:
                conn.close()

    def _initialize_schema(self) -> None:
        """Create required tables and indexes if they do not exist."""
        with self._connection() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    conversation_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS messages (
                    message_id TEXT PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY (conversation_id)
                        REFERENCES conversations(conversation_id)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_messages_conversation
                    ON messages(conversation_id);

                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    file_hash TEXT NOT NULL UNIQUE,
                    file_size_bytes INTEGER NOT NULL,
                    total_pages INTEGER,
                    chunk_count INTEGER NOT NULL DEFAULT 0,
                    stored_path TEXT NOT NULL,
                    upload_timestamp TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS users (
                    email TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL,
                    is_verified INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS email_otps (
                    email TEXT PRIMARY KEY,
                    otp_hash TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0
                );
                """
            )

    # --- Conversation operations ---

    def create_conversation(self, conversation_id: str, title: str) -> ConversationRecord:
        """Insert a new conversation row."""
        now = utc_now_iso()
        clean_title = title.strip() or "New Conversation"
        with self._connection() as conn:
            conn.execute(
                """
                INSERT INTO conversations (conversation_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (conversation_id, clean_title, now, now),
            )
        return ConversationRecord(
            conversation_id=conversation_id,
            title=clean_title,
            created_at=now,
            updated_at=now,
        )

    def get_conversation(self, conversation_id: str) -> ConversationRecord | None:
        """Fetch a single conversation by ID."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT conversation_id, title, created_at, updated_at FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
        if row is None:
            return None
        return ConversationRecord(**dict(row))

    def list_conversations(self) -> list[ConversationRecord]:
        """List all conversations ordered by most recently updated first."""
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT conversation_id, title, created_at, updated_at
                FROM conversations
                ORDER BY updated_at DESC, rowid DESC
                """
            ).fetchall()
        return [ConversationRecord(**dict(row)) for row in rows]

    def rename_conversation(self, conversation_id: str, new_title: str) -> bool:
        """Rename an existing conversation; returns True if updated."""
        clean_title = new_title.strip()
        if not clean_title:
            raise ValueError("Conversation title cannot be empty.")
        now = utc_now_iso()
        with self._connection() as conn:
            cursor = conn.execute(
                """
                UPDATE conversations
                SET title = ?, updated_at = ?
                WHERE conversation_id = ?
                """,
                (clean_title, now, conversation_id),
            )
        return cursor.rowcount > 0

    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation and cascade-delete its messages."""
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            )
        return cursor.rowcount > 0

    # --- Message operations ---

    def add_message(
        self,
        message_id: str,
        conversation_id: str,
        role: str,
        content: str,
        sources: list[dict[str, Any]] | None = None,
    ) -> MessageRecord:
        """Persist a message and bump its parent conversation's updated_at timestamp."""
        if role not in {"user", "assistant"}:
            raise ValueError(f"Invalid message role {role!r}; must be 'user' or 'assistant'.")
        if not content or not content.strip():
            raise ValueError("Message content cannot be empty.")

        now = utc_now_iso()
        source_list = list(sources or [])
        sources_json = json.dumps(source_list, ensure_ascii=False)

        with self._connection() as conn:
            exists = conn.execute(
                "SELECT 1 FROM conversations WHERE conversation_id = ?",
                (conversation_id,),
            ).fetchone()
            if exists is None:
                raise DatabaseError(f"Conversation '{conversation_id}' does not exist.")

            conn.execute(
                """
                INSERT INTO messages (message_id, conversation_id, role, content, sources_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (message_id, conversation_id, role, content, sources_json, now),
            )
            conn.execute(
                "UPDATE conversations SET updated_at = ? WHERE conversation_id = ?",
                (now, conversation_id),
            )

        return MessageRecord(
            message_id=message_id,
            conversation_id=conversation_id,
            role=role,
            content=content,
            timestamp=now,
            sources=source_list,
        )

    def get_messages(self, conversation_id: str) -> list[MessageRecord]:
        """Return all messages for a conversation in chronological insertion order."""
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT message_id, conversation_id, role, content, sources_json, timestamp
                FROM messages
                WHERE conversation_id = ?
                ORDER BY rowid ASC
                """,
                (conversation_id,),
            ).fetchall()

        messages: list[MessageRecord] = []
        for row in rows:
            parsed_sources = json.loads(row["sources_json"]) if row["sources_json"] else []
            messages.append(
                MessageRecord(
                    message_id=row["message_id"],
                    conversation_id=row["conversation_id"],
                    role=row["role"],
                    content=row["content"],
                    timestamp=row["timestamp"],
                    sources=parsed_sources,
                )
            )
        return messages

    # --- Document metadata operations ---

    def save_document_record(self, record: DocumentRecord) -> None:
        """Persist uploaded document metadata."""
        with self._connection() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO documents (
                    document_id, filename, file_type, file_hash,
                    file_size_bytes, total_pages, chunk_count, stored_path, upload_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.document_id,
                    record.filename,
                    record.file_type,
                    record.file_hash,
                    record.file_size_bytes,
                    record.total_pages,
                    record.chunk_count,
                    record.stored_path,
                    record.upload_timestamp,
                ),
            )

    def list_document_records(self) -> list[DocumentRecord]:
        """List all persisted document metadata records."""
        with self._connection() as conn:
            rows = conn.execute(
                """
                SELECT document_id, filename, file_type, file_hash, file_size_bytes,
                       total_pages, chunk_count, stored_path, upload_timestamp
                FROM documents
                ORDER BY upload_timestamp DESC
                """
            ).fetchall()
        return [DocumentRecord(**dict(row)) for row in rows]

    def get_document_record(self, document_id: str) -> DocumentRecord | None:
        """Fetch metadata for one uploaded document."""
        with self._connection() as conn:
            row = conn.execute(
                """
                SELECT document_id, filename, file_type, file_hash, file_size_bytes,
                       total_pages, chunk_count, stored_path, upload_timestamp
                FROM documents
                WHERE document_id = ?
                """,
                (document_id,),
            ).fetchone()
        return DocumentRecord(**dict(row)) if row is not None else None

    def delete_document_record(self, document_id: str) -> bool:
        """Delete a document metadata row by ID."""
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM documents WHERE document_id = ?",
                (document_id,),
            )
        return cursor.rowcount > 0
