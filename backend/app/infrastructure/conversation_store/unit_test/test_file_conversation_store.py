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