"""Unit tests for ChatService streaming method."""

import json

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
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


def _build_command():
    """Build a minimal AskQuestionCommand for streaming tests."""
    from app.services.commands.ask_question_command import AskQuestionCommand
    from app.domain.entity.message import Message
    from app.domain.enum.role import Role

    return AskQuestionCommand(
        document_name="test.pdf",
        messages=[
            Message(id="1", role=Role.USER, content="What is this?", timestamp=1234567890)
        ],
        conversation_id="conv_123",
        timestamp=1234567890,
    )


def _build_service(mock_llm):
    """Build a ChatService wired to the given mock LLM with validation skipped."""
    from app.services.chat_service import ChatService

    service = ChatService(mock_llm)
    service._validate_document = MagicMock()
    return service


def _tokens_llm(*tokens):
    """An LLM mock whose stream_chat yields the given tokens then completes."""
    mock_llm = AsyncMock(spec=LLMService)

    async def mock_stream(*args, **kwargs):
        for token in tokens:
            yield {"choices": [{"delta": {"content": token}}]}

    mock_llm.stream_chat = mock_stream
    mock_llm.agent_complete_chat = AsyncMock(return_value="".join(tokens))
    return mock_llm


@pytest.mark.asyncio
async def test_stream_chat_emits_at_most_one_terminal_event() -> None:
    """Test that the stream emits at most one terminal event and it is last.

    The SSE contract is that the stream is terminal after either ``done`` or
    ``error``. This test collects the full event sequence and asserts that no more
    than one terminal event (``done`` or ``error``) is ever emitted, and that the
    terminal event is always the final event.
    """
    mock_llm = _tokens_llm("Hello", " world")
    service = _build_service(mock_llm)
    command = _build_command()

    events = [event async for event in service.stream_chat(command) if isinstance(event, dict)]

    terminal_events = [e for e in events if e.get("type") in ("done", "error")]
    assert len(terminal_events) <= 1, (
        f"expected at most one terminal event, got {len(terminal_events)} "
        f"in sequence {[e.get('type') for e in events]}"
    )

    if terminal_events:
        assert events[-1].get("type") in ("done", "error"), (
            f"expected the terminal event to be last, got "
            f"{[e.get('type') for e in events]}"
        )


@pytest.mark.asyncio
async def test_stream_chat_suppresses_error_after_terminal_event() -> None:
    """Test that no error event is emitted once a terminal event has been sent.

    This captures the F1 invariant directly: once ``done`` (or ``error``) has been
    emitted, the stream is terminal and no further event — especially an ``error`` —
    may be sent, even if an exception occurs during cleanup. We simulate a cleanup
    exception by throwing it into the suspended generator after ``done`` and assert
    that no additional event is emitted.
    """
    mock_llm = _tokens_llm("Hello", " world")
    service = _build_service(mock_llm)
    command = _build_command()

    generator = service.stream_chat(command)

    # Advance the generator until the done event has been emitted.
    done_seen = False
    while not done_seen:
        event = await generator.__anext__()
        if isinstance(event, dict) and event.get("type") == "done":
            done_seen = True

    assert done_seen, "expected the stream to emit a done event"

    # Now simulate an exception during cleanup, after the terminal done event has
    # already been emitted. With the terminal-event guard in place, the error path
    # is suppressed and the generator simply terminates without emitting another
    # event. Without the guard, the except block would emit an extra error event.
    try:
        result = await generator.athrow(Exception("cleanup error"))
        # If athrow returned a value, the generator emitted an event while handling
        # the exception. That would mean an event followed the terminal one.
        pytest.fail(
            f"generator emitted an event after the terminal done event: {result}"
        )
    except StopAsyncIteration:
        # The generator terminated without emitting any further event — the
        # invariant holds.
        pass


@pytest.mark.asyncio
async def test_stream_chat_done_event_citations_are_json_serializable() -> None:
    """Test that the done event carries citations as JSON-serializable data.

    The route handler serializes each SSE payload with ``json.dumps``; Pydantic
    model instances cannot be serialized that way, so the service must convert
    citation models to plain dicts before emitting the event.
    """
    mock_llm = _tokens_llm("Hello", " world")

    # Return a single chunk so _extract_citations builds one Citation model.
    with patch(
        "app.services.chat_service.get_the_most_relevant_chunks",
        new=AsyncMock(return_value=[{"text": "Some cited passage.", "page": 3}]),
    ):
        service = _build_service(mock_llm)
        command = _build_command()

        done_data = None
        async for event in service.stream_chat(command):
            if isinstance(event, dict) and event.get("type") == "done":
                done_data = event["data"]

    assert done_data is not None, "expected the stream to emit a done event"
    assert "citations" in done_data

    # The route handler serializes the event data with json.dumps; this must not
    # raise TypeError for citation values.
    serialized = json.dumps(done_data, ensure_ascii=False)

    assert json.loads(serialized)["citations"] == [{"page": 3, "text": "Some cited passage."}]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])