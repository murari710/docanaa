"""Conversation memory manager isolating per-conversation history across sessions."""

from typing import Any
import uuid

from database.db_manager import (
    ConversationRecord,
    DatabaseManager,
    MessageRecord,
)


class ConversationNotFoundError(Exception):
    """Raised when operating on a conversation_id that does not exist."""


class ConversationManager:
    """High-level manager for persistent multi-turn conversations."""

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager()

    def create_conversation(self, title: str = "New Conversation") -> ConversationRecord:
        """Create and persist a new independent conversation."""
        conversation_id = str(uuid.uuid4())
        return self.db.create_conversation(conversation_id=conversation_id, title=title)

    def get_conversation(self, conversation_id: str) -> ConversationRecord:
        """Retrieve conversation metadata or raise ConversationNotFoundError."""
        record = self.db.get_conversation(conversation_id)
        if record is None:
            raise ConversationNotFoundError(f"Conversation '{conversation_id}' not found.")
        return record

    def list_conversations(self) -> list[ConversationRecord]:
        """List all saved conversations sorted by recent activity."""
        return self.db.list_conversations()

    def rename_conversation(self, conversation_id: str, new_title: str) -> ConversationRecord:
        """Rename an existing conversation and return the updated record."""
        updated = self.db.rename_conversation(conversation_id, new_title)
        if not updated:
            raise ConversationNotFoundError(f"Conversation '{conversation_id}' not found.")
        return self.get_conversation(conversation_id)

    def delete_conversation(self, conversation_id: str) -> bool:
        """Delete a conversation and all its messages."""
        return self.db.delete_conversation(conversation_id)

    def add_user_message(self, conversation_id: str, content: str) -> MessageRecord:
        """Store a user message inside the specified conversation."""
        self.get_conversation(conversation_id)
        message_id = str(uuid.uuid4())
        return self.db.add_message(
            message_id=message_id,
            conversation_id=conversation_id,
            role="user",
            content=content,
            sources=[],
        )

    def add_assistant_message(
        self,
        conversation_id: str,
        content: str,
        sources: list[dict[str, Any]] | None = None,
    ) -> MessageRecord:
        """Store an assistant response and its supporting source citations."""
        self.get_conversation(conversation_id)
        message_id = str(uuid.uuid4())
        return self.db.add_message(
            message_id=message_id,
            conversation_id=conversation_id,
            role="assistant",
            content=content,
            sources=sources or [],
        )

    def get_history(self, conversation_id: str) -> list[MessageRecord]:
        """Return full message history strictly scoped to one conversation."""
        self.get_conversation(conversation_id)
        return self.db.get_messages(conversation_id)

    def get_prompt_history(
        self,
        conversation_id: str,
        max_messages: int = 6,
    ) -> list[dict[str, str]]:
        """Return recent turns from this conversation formatted for RAG prompt context."""
        messages = self.get_history(conversation_id)
        recent = messages[-max_messages:] if max_messages > 0 else []
        return [{"role": msg.role, "content": msg.content} for msg in recent]
