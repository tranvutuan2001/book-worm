"""Tests for FileConversationStore: the concrete adapter that writes conversations to disk."""
import json
from pathlib import Path

import pytest

from app.domain.entity.conversation import Conversation
from app.domain.entity.message import Message
from app.domain.enum.role import Role
from app.domain.value_object.citation import Citation
from app.infrastructure.conversation_store.file_conversation_store import FileConversationStore
from app.util.exceptions import ConversationStorageError


def test_save_writes_the_conversation_as_json(tmp_path: Path) -> None:
    store = FileConversationStore(storage_path=tmp_path)

    conversation = Conversation(
        id="conv_123",
        document_name="sample.pdf",
        message_list=[
            Message(id="msg_1", role=Role.USER, content="What is this?", timestamp=1674567890),
            Message(
                id="msg_2",
                role=Role.ASSISTANT,
                content="It is a test.",
                timestamp=1674567891,
                citations=[Citation(page=1, text="test passage")],
            ),
        ],
        updated_at=1674567892,
    )

    store.save(conversation)

    file_path = tmp_path / "conv_123.json"
    assert file_path.exists()

    loaded = json.loads(file_path.read_text())
    assert loaded["id"] == "conv_123"
    assert loaded["document_name"] == "sample.pdf"
    assert len(loaded["message_list"]) == 2
    assert loaded["message_list"][0]["role"] == "user"
    assert loaded["message_list"][1]["citations"][0]["page"] == 1


def test_save_creates_the_directory_if_missing(tmp_path: Path) -> None:
    storage_dir = tmp_path / "nested" / "conversations"
    store = FileConversationStore(storage_path=storage_dir)

    conversation = Conversation(id="conv_456", document_name=None, message_list=[], updated_at=1674567890)

    store.save(conversation)

    file_path = storage_dir / "conv_456.json"
    assert file_path.exists()


def test_save_raises_conversation_storage_error_when_write_fails(tmp_path: Path, monkeypatch) -> None:
    store = FileConversationStore(storage_path=tmp_path)

    # Simulate a write failure by patching Path.write_text to raise OSError
    def fail_write(*_args, **_kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(Path, "write_text", fail_write)

    conversation = Conversation(id="conv_789", document_name=None, message_list=[], updated_at=1674567890)

    with pytest.raises(ConversationStorageError):
        store.save(conversation)


def test_save_preserves_reasoning_and_citations(tmp_path: Path) -> None:
    store = FileConversationStore(storage_path=tmp_path)

    conversation = Conversation(
        id="conv_reasoning",
        document_name=None,
        message_list=[
            Message(
                id="msg_1",
                role=Role.ASSISTANT,
                content="The answer is 42.",
                timestamp=1674567890,
                reasoning="I need to think about this.",
                citations=[Citation(page=5, text="the answer is 42")],
            ),
        ],
        updated_at=1674567891,
    )

    store.save(conversation)

    file_path = tmp_path / "conv_reasoning.json"
    loaded = json.loads(file_path.read_text())

    assert loaded["message_list"][0]["reasoning"] == "I need to think about this."
    assert loaded["message_list"][0]["citations"][0]["text"] == "the answer is 42"


def _stored(conversation_id: str, document_name: str | None, updated_at: int) -> Conversation:
    """A conversation with one user message, written under the given id."""
    return Conversation(
        id=conversation_id,
        document_name=document_name,
        message_list=[Message(id="msg_1", role=Role.USER, content="What is this?", timestamp=updated_at)],
        updated_at=updated_at,
    )


def test_list_all_returns_an_empty_list_when_no_conversations_are_stored(tmp_path: Path) -> None:
    """An empty store yields an empty list, never null."""
    store = FileConversationStore(storage_path=tmp_path)

    assert store.list_all() == []


def test_list_all_returns_every_stored_conversation(tmp_path: Path) -> None:
    """The store hands back what it holds, in whatever order the files come."""
    store = FileConversationStore(storage_path=tmp_path)
    store.save(_stored("conv_b", None, 567))
    store.save(_stored("conv_a", "sample.pdf", 123))

    listed = store.list_all()

    assert len(listed) == 2
    assert sorted(conversation.id for conversation in listed) == ["conv_a", "conv_b"]
    assert all(conversation.document_name in (None, "sample.pdf") for conversation in listed)


def test_list_all_returns_conversations_without_available_document_info(tmp_path: Path) -> None:
    """A conversation whose document is no longer available returns its message list without document information."""
    store = FileConversationStore(storage_path=tmp_path)
    saved = _stored("conv_simple", None, 456)
    store.save(saved)

    listed = store.list_all()

    assert len(listed) == 1
    assert listed[0].model_dump() == saved.model_dump()


def test_list_all_preserves_reasoning_and_citations(tmp_path: Path) -> None:
    """The stored reasoning and citations read back preserved for chat."""
    store = FileConversationStore(storage_path=tmp_path)
    conversation = Conversation(
        id="conv_reasoning_read",
        document_name=None,
        message_list=[
            Message(
                id="msg_a",
                role=Role.ASSISTANT,
                content="The answer is 42.",
                timestamp=1_700_000_000,
                reasoning="I need to think about this.",
                citations=[Citation(page=5, text="the answer is 42")],
            ),
        ],
        updated_at=1_700_000_001,
    )
    store.save(conversation)

    listed = store.list_all()

    assert len(listed) == 1
    restored = listed[0]
    assert restored.message_list[0].reasoning == "I need to think about this."
    assert restored.message_list[0].citations == [Citation(page=5, text="the answer is 42")]


def test_get_returns_the_saved_conversation(tmp_path: Path) -> None:
    """Read it back by id."""
    store = FileConversationStore(storage_path=tmp_path)
    saved = _stored("conv_delta", "sample.pdf", 123)
    store.save(saved)

    loaded = store.get("conv_delta")

    assert loaded is not None
    assert loaded.model_dump() == saved.model_dump()


def test_get_returns_none_for_a_missing_conversation(tmp_path: Path) -> None:
    """A missing conversation id reports none rather than raising."""
    store = FileConversationStore(storage_path=tmp_path)

    assert store.get("conv_missing") is None