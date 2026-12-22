"""Phase 9 tests: SQLite persistence, conversation isolation, CRUD, and restart survival."""

from pathlib import Path

import pytest

from database import DatabaseManager
from memory import ConversationManager, ConversationNotFoundError


def test_conversation_lifecycle_and_restart_persistence(tmp_path: Path) -> None:
    """Conversations and messages must survive database reopening across restarts."""
    db_path = tmp_path / "data" / "assistant.db"
    manager = ConversationManager(DatabaseManager(db_path=db_path))

    conv = manager.create_conversation("Architecture Q&A")
    u_msg = manager.add_user_message(conv.conversation_id, "What is RAG?")
    a_msg = manager.add_assistant_message(
        conv.conversation_id,
        "RAG stands for Retrieval-Augmented Generation.",
        sources=[{"filename": "guide.pdf", "page_number": 1, "location": "Page 1"}],
    )

    assert u_msg.role == "user"
    assert a_msg.role == "assistant"
    assert a_msg.sources[0]["filename"] == "guide.pdf"

    # Simulate application restart with a fresh DatabaseManager & ConversationManager.
    restarted = ConversationManager(DatabaseManager(db_path=db_path))
    listed = restarted.list_conversations()
    assert len(listed) == 1
    assert listed[0].title == "Architecture Q&A"

    history = restarted.get_history(conv.conversation_id)
    assert len(history) == 2
    assert history[0].content == "What is RAG?"
    assert history[1].sources[0]["page_number"] == 1

    # Continue the reopened conversation.
    restarted.add_user_message(conv.conversation_id, "Give an example.")
    prompt_turns = restarted.get_prompt_history(conv.conversation_id)
    assert len(prompt_turns) == 3
    assert prompt_turns[-1]["content"] == "Give an example."


def test_independent_conversations_remain_isolated(tmp_path: Path) -> None:
    """Messages from one conversation must never appear in another conversation."""
    db_path = tmp_path / "assistant.db"
    manager = ConversationManager(DatabaseManager(db_path=db_path))

    conv_a = manager.create_conversation("HR Policy")
    conv_b = manager.create_conversation("Budget Review")

    manager.add_user_message(conv_a.conversation_id, "How many leave days?")
    manager.add_assistant_message(conv_a.conversation_id, "20 days.")

    manager.add_user_message(conv_b.conversation_id, "What is the cloud budget?")

    hist_a = manager.get_history(conv_a.conversation_id)
    hist_b = manager.get_history(conv_b.conversation_id)

    assert len(hist_a) == 2
    assert all("budget" not in m.content.lower() for m in hist_a)
    assert len(hist_b) == 1
    assert hist_b[0].content == "What is the cloud budget?"


def test_rename_and_delete_conversation_cascades_messages(tmp_path: Path) -> None:
    """Renaming updates title; deleting removes both conversation and messages."""
    db_path = tmp_path / "assistant.db"
    db = DatabaseManager(db_path=db_path)
    manager = ConversationManager(db)

    conv = manager.create_conversation("Draft")
    manager.add_user_message(conv.conversation_id, "Hello")

    renamed = manager.rename_conversation(conv.conversation_id, "Final Review")
    assert renamed.title == "Final Review"

    assert manager.delete_conversation(conv.conversation_id) is True
    assert manager.list_conversations() == []
    assert db.get_messages(conv.conversation_id) == []

    with pytest.raises(ConversationNotFoundError):
        manager.get_history(conv.conversation_id)
