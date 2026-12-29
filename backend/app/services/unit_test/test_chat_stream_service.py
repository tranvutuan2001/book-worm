"""Unit tests for ChatService streaming method."""

import json

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from app.infrastructure.llm_connector.llm_service import LLMService


@pytest.mark.asyncio
async def test_stream_chat_yields_thought_events_for_content_deltas() -> None:
    """Test that stream_chat emits content deltas as thought events."""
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

    mock_conversation_service = MagicMock()
    service = ChatService(mock_llm, mock_conversation_service)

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

    # Collect all thought deltas (both reasoning and content)
    thought_deltas = []
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "thought":
            thought_deltas.append(event["data"]["delta"])

    # Should have yielded both tokens as thought events
    assert thought_deltas == ["Hello", " world"]


@pytest.mark.asyncio
async def test_stream_chat_handles_multitoken_responses() -> None:
    """Test that stream_chat correctly yields multiple tokens as thought events."""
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

    mock_conversation_service = MagicMock()
    service = ChatService(mock_llm, mock_conversation_service)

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

    # Collect all thought deltas (both reasoning and content)
    thought_deltas = []
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "thought":
            thought_deltas.append(event["data"]["delta"])

    # Should have yielded both tokens as thought events
    assert thought_deltas == ["I'm thinking", " about this"]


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

    mock_conversation_service = MagicMock()
    service = ChatService(mock_llm, mock_conversation_service)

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

    mock_conversation_service = MagicMock()
    service = ChatService(mock_llm, mock_conversation_service)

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

    mock_conversation_service = MagicMock()
    service = ChatService(mock_llm, mock_conversation_service)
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


def _deltas_llm(delta_dicts):
    """An LLM mock whose stream_chat yields the given internal delta dicts.

    Each entry of ``delta_dicts`` becomes one chunk's delta, mirroring the
    internal chunk contract between LLMService and ChatService.
    """
    mock_llm = AsyncMock(spec=LLMService)

    async def mock_stream(*args, **kwargs):
        for delta in delta_dicts:
            yield {"choices": [{"delta": delta}]}

    mock_llm.stream_chat = mock_stream
    answer = "".join(delta.get("content") or "" for delta in delta_dicts)
    mock_llm.agent_complete_chat = AsyncMock(return_value=answer)
    return mock_llm


@pytest.mark.asyncio
async def test_stream_chat_emits_thought_events_for_reasoning_and_content() -> None:
    """Test that both reasoning and content deltas are emitted as thought events.

    oMLX sends the model's reasoning in a dedicated ``reasoning_content`` field on
    each stream delta, and the draft answer in ``content``. ChatService must surface
    both as ``thought`` events, in order, so the collapsible window shows all model
    output during streaming. Only the final verified answer appears via the done event.
    """
    mock_llm = _deltas_llm([
        {"reasoning_content": "I should"},
        {"reasoning_content": " think"},
        {"content": "84"},
    ])

    service = _build_service(mock_llm)
    command = _build_command()

    thought_deltas = []
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "thought":
            thought_deltas.append(event["data"]["delta"])

    # Both reasoning and content deltas produce thought events, in order
    assert thought_deltas == ["I should", " think", "84"]


@pytest.mark.asyncio
async def test_stream_chat_thought_events_then_verifying_then_done() -> None:
    """Test the event ordering: thought deltas, one verifying event, then done.

    The frontend shows all model output (reasoning and draft answer) in the
    collapsible window during streaming. Only the final verified answer appears
    as main content via the terminal done event.
    """
    mock_llm = _deltas_llm([
        {"reasoning_content": "thinking"},
        {"content": "answer"},
    ])

    service = _build_service(mock_llm)
    command = _build_command()

    events = [event async for event in service.stream_chat(command)]

    assert [event["type"] for event in events] == ["thought", "thought", "verifying", "done"]
    assert events[2]["data"] == {}


@pytest.mark.asyncio
async def test_stream_chat_announces_the_check_before_it_is_called() -> None:
    """Test that verifying is sent before the check's model call, not after it.

    The check can take as long as the draft did, so a late announcement would leave
    the reader without any sign of what is happening.
    """
    mock_llm = _tokens_llm("Hello", " world")
    stream = _build_service(mock_llm).stream_chat(_build_command())

    while (await anext(stream))["type"] != "verifying":
        pass

    mock_llm.agent_complete_chat.assert_not_awaited()
    assert (await anext(stream))["type"] == "done"
    mock_llm.agent_complete_chat.assert_awaited_once()


@pytest.mark.asyncio
async def test_stream_chat_failed_check_ends_with_error_after_verifying() -> None:
    """Test that a check that fails is announced and then reported as an error."""
    mock_llm = _tokens_llm("Hello")
    mock_llm.agent_complete_chat.side_effect = Exception("model unavailable")

    events = [event async for event in _build_service(mock_llm).stream_chat(_build_command())]

    assert [event["type"] for event in events] == ["thought", "verifying", "error"]
    assert "model unavailable" not in events[-1]["data"]["message"]


@pytest.mark.asyncio
async def test_stream_chat_done_event_carries_full_reasoning() -> None:
    """Test that the done event carries the full accumulated reasoning.

    The frontend stores reasoning and answer as separate fields on the message,
    so the done event must carry the complete thought text alongside the answer.
    """
    mock_llm = _deltas_llm([
        {"reasoning_content": "I should"},
        {"reasoning_content": " think"},
        {"content": "84"},
    ])

    service = _build_service(mock_llm)
    command = _build_command()

    done_data = None
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "done":
            done_data = event["data"]

    assert done_data is not None, "expected the stream to emit a done event"
    assert done_data["reasoning"] == "I should think"
    # The answer text is unaffected by the reasoning.
    assert done_data["message"] == "84"


@pytest.mark.asyncio
async def test_stream_chat_content_deltas_produce_thought_events() -> None:
    """Test that content deltas are emitted as thought events.

    With the thinking level off, oMLX sends only content deltas (verified against
    the live server: no ``reasoning_content`` field appears on any chunk). The
    service emits these as thought events, and the done event carries an empty
    reasoning field.
    """
    mock_llm = _deltas_llm([{"content": "84"}])

    service = _build_service(mock_llm)
    command = _build_command()

    thought_deltas = []
    done_data = None
    async for event in service.stream_chat(command):
        if isinstance(event, dict) and event.get("type") == "thought":
            thought_deltas.append(event["data"]["delta"])
        elif isinstance(event, dict) and event.get("type") == "done":
            done_data = event["data"]

    # Content deltas produce thought events
    assert thought_deltas == ["84"]
    assert done_data is not None
    assert done_data["reasoning"] == ""


@pytest.mark.asyncio
async def test_stream_chat_cut_off_mid_thought_emits_partial_thought_then_error() -> None:
    """Test that a stream that ends mid-thought surfaces the partial thought, then an error.

    When the connection drops while the model is still reasoning, the thought
    deltas received so far must still be emitted (the frontend keeps them as the
    message's ``reasoning`` field), followed by the error event. No done event is
    emitted, because the stream never completed.
    """
    mock_llm = AsyncMock(spec=LLMService)

    async def mock_stream(*args, **kwargs):
        yield {"choices": [{"delta": {"reasoning_content": "I was thinking"}}]}
        raise Exception("connection lost")

    mock_llm.stream_chat = mock_stream

    service = _build_service(mock_llm)
    command = _build_command()

    event_types = []
    thought_deltas = []
    error_events = []
    async for event in service.stream_chat(command):
        if isinstance(event, dict):
            event_types.append(event.get("type"))
            if event.get("type") == "thought":
                thought_deltas.append(event["data"]["delta"])
            elif event.get("type") == "error":
                error_events.append(event["data"]["message"])

    assert thought_deltas == ["I was thinking"]
    assert len(error_events) == 1
    # The draft never finished, so no check is announced and no answer is sent.
    assert event_types == ["thought", "error"]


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