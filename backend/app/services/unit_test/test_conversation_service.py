"""Unit tests for ConversationService — the store-and-read-conversation use cases.

The storage contract (``ConversationStore``) is an external dependency from the
service's point of view, so these tests mock it and assert on what the service
hands to it: the conversation record built from the command, with the save time
taken from the server clock.  The read side is asserted on what the service
returns: summaries sorted most recent first, and the full record for one id.
"""

import time

import pytest
from unittest.mock import MagicMock

from app.domain.entity.conversation import Conversation
from app.domain.entity.message import Message
from app.domain.enum.role import Role
from app.domain.value_object.citation import Citation
from app.services.commands.get_conversation_command import GetConversationCommand
from app.services.commands.list_conversations_command import ListConversationsCommand
from app.services.commands.store_conversation_command import StoreConversationCommand
from app.services.conversation_service import ConversationService


def _mock_store():
    """A ConversationStore mock that records what it was asked to save."""
    store = MagicMock()
    return store


def _build_service(mock_store):
    """Build a ConversationService wired to the given mock store."""
    return ConversationService(conversation_store=mock_store)


def _conversation(conversation_id: str, updated_at: int, first_question: str = "What is this?") -> Conversation:
    """A stored conversation carrying one user message, for the read-side tests."""
    return Conversation(
        id=conversation_id,
        document_name="test.pdf",
        message_list=[Message(id="msg_1", role=Role.USER, content=first_question, timestamp=updated_at)],
        updated_at=updated_at,
    )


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


@pytest.mark.asyncio
async def test_list_conversations_returns_a_summary_of_every_stored_conversation() -> None:
    """The list endpoint shows each conversation as a summary, without the message list."""
    mock_store = _mock_store()
    mock_store.list_all.return_value = [
        _conversation("conv_b", 1_000_000, "Where is the harbour?"),
        _conversation("conv_a", 2_000_000, "What is this?"),
    ]
    service = _build_service(mock_store)

    summaries = await service.list_conversations(ListConversationsCommand())

    assert [summary.id for summary in summaries] == ["conv_a", "conv_b"]
    assert [summary.first_question for summary in summaries] == ["What is this?", "Where is the harbour?"]
    assert all(summary.document_name == "test.pdf" for summary in summaries)
    assert not hasattr(summaries[0], "message_list")


@pytest.mark.asyncio
async def test_list_conversations_orders_by_most_recent_first() -> None:
    """The store hands conversations back in any order; the service returns them newest first."""
    mock_store = _mock_store()
    mock_store.list_all.return_value = [
        _conversation("conv_old", 100, "Older question"),
        _conversation("conv_newest", 300, "Newest question"),
        _conversation("conv_mid", 200, "Middle question"),
    ]
    service = _build_service(mock_store)

    summaries = await service.list_conversations(ListConversationsCommand())

    assert [summary.id for summary in summaries] == ["conv_newest", "conv_mid", "conv_old"]


@pytest.mark.asyncio
async def test_list_conversations_takes_first_question_only() -> None:
    """first_question is the content of the first user message, and it is derived in the service."""
    mock_store = _mock_store()
    mock_store.list_all.return_value = [
        Conversation(
            id="conv_mix",
            document_name="test.pdf",
            message_list=[
                Message(id="msg_system", role=Role.SYSTEM, content="system", timestamp=1),
                Message(id="msg_u", role=Role.USER, content="The first user question.", timestamp=2),
                Message(id="msg_a", role=Role.ASSISTANT, content="The answer.", timestamp=3),
                Message(id="msg_u2", role=Role.USER, content="The second user question.", timestamp=4),
            ],
            updated_at=500,
        ),
    ]
    service = _build_service(mock_store)

    summaries = await service.list_conversations(ListConversationsCommand())

    assert summaries[0].first_question == "The first user question."
    assert summaries[0].document_name == "test.pdf"


@pytest.mark.asyncio
async def test_list_conversations_returns_empty_summary_list_when_no_conversations_stored() -> None:
    """An empty store yields an empty summary list, never null."""
    mock_store = _mock_store()
    mock_store.list_all.return_value = []
    service = _build_service(mock_store)

    summaries = await service.list_conversations(ListConversationsCommand())

    assert summaries == []


@pytest.mark.asyncio
async def test_get_conversation_returns_the_saved_conversation_unchanged() -> None:
    """The same stored exchange comes back through the get endpoint."""
    mock_store = _mock_store()
    saved = _conversation("conv_deluxe", 1_000_000, "Tell me about harburg harbour.")
    mock_store.get.return_value = saved
    service = _build_service(mock_store)

    result = await service.get_conversation(GetConversationCommand(conversation_id="conv_deluxe"))

    assert result is saved
    mock_store.get.assert_called_once_with("conv_deluxe")


@pytest.mark.asyncio
async def test_get_conversation_returns_none_for_a_missing_id() -> None:
    """A missing conversation id reports none rather than raising."""
    mock_store = _mock_store()
    mock_store.get.return_value = None
    service = _build_service(mock_store)

    result = await service.get_conversation(GetConversationCommand(conversation_id="conv_missing"))

    assert result is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])