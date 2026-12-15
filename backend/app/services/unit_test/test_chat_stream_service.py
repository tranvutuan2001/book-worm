"""Unit tests for ChatService streaming method."""

import pytest
from unittest.mock import AsyncMock, MagicMock
from app.infrastructure.llm_connector.llm_service import LLMService


@pytest.mark.asyncio
async def test_stream_chat_yields_message_events() -> None:
    """Test that stream_chat yields message events with delta tokens."""
    # Create a mock LLM service
    mock_llm = AsyncMock(spec=LLMService)

    # Mock the stream method to return an async iterator
    async def mock_stream(*args, **kwargs):
        for token in ["Hello", " world"]:
            yield {"choices": [{"delta": {"content": token}}]}

    mock_llm.stream_chat = mock_stream

    # Mock the verification and citation methods
    mock_llm.agent_complete_chat = AsyncMock(return_value="Hello world")

    # Create ChatService with the mock
    from app.services.chat_service import ChatService

    service = ChatService(mock_llm)

    # Mock the document validation to skip file existence check
    service._validate_document = MagicMock()

    # Create a command
    from app.services.commands.ask_question_command import AskQuestionCommand
    from app.domain.entity.message import Message
    from app.domain.enum.role import Role

    command = AskQuestionCommand(
        document_name="test.pdf",
        messages=[
            Message(id="1", role=Role.USER, content="What is this?", timestamp=1234567890)
        ],
        conversation_id="conv_123",
        timestamp=1234567890,
    )

    # Collect all message deltas
    message_deltas = []
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "message":
            message_deltas.append(event["data"]["delta"])

    # Should have yielded both tokens as message events
    assert message_deltas == ["Hello", " world"]


@pytest.mark.asyncio
async def test_stream_chat_handles_multitoken_responses() -> None:
    """Test that stream_chat correctly yields multiple tokens as message events."""
    # Create a mock LLM service
    mock_llm = AsyncMock(spec=LLMService)

    # Mock the stream method to return an async iterator with multiple tokens
    async def mock_stream(*args, **kwargs):
        for token in ["I'm thinking", " about this"]:
            yield {"choices": [{"delta": {"content": token}}]}

    mock_llm.stream_chat = mock_stream
    mock_llm.agent_complete_chat = AsyncMock(return_value="I'm thinking about this")

    # Create ChatService with the mock
    from app.services.chat_service import ChatService

    service = ChatService(mock_llm)

    # Mock the document validation to skip file existence check
    service._validate_document = MagicMock()

    # Create a command
    from app.services.commands.ask_question_command import AskQuestionCommand
    from app.domain.entity.message import Message
    from app.domain.enum.role import Role

    command = AskQuestionCommand(
        document_name="test.pdf",
        messages=[
            Message(id="1", role=Role.USER, content="What is this?", timestamp=1234567890)
        ],
        conversation_id="conv_123",
        timestamp=1234567890,
    )

    # Collect all message deltas
    message_deltas = []
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "message":
            message_deltas.append(event["data"]["delta"])

    # Should have yielded both tokens as message events
    assert message_deltas == ["I'm thinking", " about this"]


@pytest.mark.asyncio
async def test_stream_chat_yields_done_event() -> None:
    """Test that stream_chat returns a done event after streaming."""
    # Create a mock LLM service
    mock_llm = AsyncMock(spec=LLMService)

    # Mock the stream method to return an async iterator
    async def mock_stream(*args, **kwargs):
        for token in ["Hello", " world"]:
            yield {"choices": [{"delta": {"content": token}}]}

    mock_llm.stream_chat = mock_stream
    mock_llm.agent_complete_chat = AsyncMock(return_value="Hello world")

    # Create ChatService with the mock
    from app.services.chat_service import ChatService

    service = ChatService(mock_llm)

    # Mock the document validation to skip file existence check
    service._validate_document = MagicMock()

    # Create a command
    from app.services.commands.ask_question_command import AskQuestionCommand
    from app.domain.entity.message import Message
    from app.domain.enum.role import Role

    command = AskQuestionCommand(
        document_name="test.pdf",
        messages=[
            Message(id="1", role=Role.USER, content="What is this?", timestamp=1234567890)
        ],
        conversation_id="conv_123",
        timestamp=1234567890,
    )

    # Collect the final result
    done_data = None
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "done":
            done_data = event["data"]

    # Should have a done event with the complete response
    assert done_data is not None
    assert "message" in done_data
    assert "conversation_id" in done_data
    assert "timestamp" in done_data


@pytest.mark.asyncio
async def test_stream_chat_handles_error() -> None:
    """Test that stream_chat handles errors and yields an error event."""
    # Create a mock LLM service that raises an exception
    mock_llm = AsyncMock(spec=LLMService)

    # Mock the stream method to raise an exception
    async def mock_stream(*args, **kwargs):
        raise Exception("Test error")
        yield  # Never reached, but needed for async generator syntax

    mock_llm.stream_chat = mock_stream

    # Create ChatService with the mock
    from app.services.chat_service import ChatService

    service = ChatService(mock_llm)

    # Mock the document validation to skip file existence check
    service._validate_document = MagicMock()

    # Create a command
    from app.services.commands.ask_question_command import AskQuestionCommand
    from app.domain.entity.message import Message
    from app.domain.enum.role import Role

    command = AskQuestionCommand(
        document_name="test.pdf",
        messages=[
            Message(id="1", role=Role.USER, content="What is this?", timestamp=1234567890)
        ],
        conversation_id="conv_123",
        timestamp=1234567890,
    )

    # Run the stream and collect the error event
    error_data = None
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "error":
            error_data = event["data"]

    # Should have an error event with a message
    assert error_data is not None
    assert "message" in error_data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])