"""Unit tests for ConversationService — the store-a-conversation use case.

The storage contract (``ConversationStore``) is an external dependency from the
service's point of view, so these tests mock it and assert on what the service
hands to it: the conversation record built from the command, with the save time
taken from the server clock.
"""

import time

import pytest
from unittest.mock import MagicMock

from app.domain.entity.message import Message
from app.domain.enum.role import Role
from app.domain.value_object.citation import Citation
from app.services.commands.store_conversation_command import StoreConversationCommand
from app.services.conversation_service import ConversationService


def _mock_store():
    """A ConversationStore mock that records what it was asked to save."""
    store = MagicMock()
    return store


def _build_service(mock_store):
    """Build a ConversationService wired to the given mock store."""
    return ConversationService(conversation_store=mock_store)


def test_store_saves_the_conversation_built_from_the_command() -> None:
    """The service persists the command's exchange under its conversation id."""
    mock_store = _mock_store()
    service = _build_service(mock_store)

    command = StoreConversationCommand(
        conversation_id="conv_123",
        document_name="test.pdf",
        message_list=[
            Message(id="msg_1", role=Role.USER, content="What is this?", timestamp=1234567890)
        ],
    )

    service.store(command)

    mock_store.save.assert_called_once()
    saved = mock_store.save.call_args.args[0]
    assert saved.id == "conv_123"
    assert saved.document_name == "test.pdf"
    assert len(saved.message_list) == 1
    assert saved.message_list[0].role == Role.USER


def test_store_stamps_updated_at_from_the_server_clock() -> None:
    """updated_at comes from the server clock at save time, in Unix milliseconds."""
    mock_store = _mock_store()
    service = _build_service(mock_store)

    before = int(time.time() * 1000)
    service.store(
        StoreConversationCommand(
            conversation_id="conv_123",
            document_name=None,
            message_list=[],
        )
    )
    after = int(time.time() * 1000)

    saved = mock_store.save.call_args.args[0]
    assert isinstance(saved.updated_at, int)
    assert before <= saved.updated_at <= after


def test_store_keeps_a_document_name_of_none() -> None:
    """A conversation with no document selected is stored with a null document_name."""
    mock_store = _mock_store()
    service = _build_service(mock_store)

    service.store(
        StoreConversationCommand(
            conversation_id="conv_123",
            document_name=None,
            message_list=[],
        )
    )

    saved = mock_store.save.call_args.args[0]
    assert saved.document_name is None


def test_store_passes_messages_citations_and_reasoning_through() -> None:
    """The stored record keeps assistant citations and reasoning, as the request carries them."""
    mock_store = _mock_store()
    service = _build_service(mock_store)

    message_list = [
        Message(
            id="msg_1",
            role=Role.USER,
            content="What is this?",
            timestamp=1234567890,
        ),
        Message(
            id="msg_2",
            role=Role.ASSISTANT,
            content="This is a test file.",
            timestamp=1234567891,
            reasoning="The user asked what this is.",
            citations=[Citation(page=3, text="A test file.")],
        ),
    ]

    service.store(
        StoreConversationCommand(
            conversation_id="conv_123",
            document_name="test.pdf",
            message_list=message_list,
        )
    )

    saved = mock_store.save.call_args.args[0]
    assert saved.message_list[1].citations == [Citation(page=3, text="A test file.")]
    assert saved.message_list[1].reasoning == "The user asked what this is."


if __name__ == "__main__":
    pytest.main([__file__, "-v"])