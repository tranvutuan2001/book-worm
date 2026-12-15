"""Unit tests for LLMService — the oMLX adapter.

These tests exercise the streaming chat-completion path only, which is the path
that carries the model's reasoning. The Pydantic AI non-streaming path
(``agent_complete_chat``) is out of scope: it sends no reasoning and is unchanged.
"""

import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

from app.domain.entity.agent import Agent
from app.domain.entity.message import Message
from app.domain.enum.role import Role
from app.domain.enum.thinking_level import ThinkingLevel
from app.domain.value_object.chat_model_setting import ChatModelSettings
from app.infrastructure.llm_connector.llm_service import LLMService


def _chunk(content, reasoning):
    """A fake OpenAI stream chunk carrying the given delta fields.

    ``reasoning`` maps to oMLX's non-standard ``reasoning_content`` field on the
    delta; the real SDK retains it because ``ChoiceDelta`` allows extra fields.
    """
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=content, reasoning_content=reasoning))]
    )


def _build_service(chunks):
    """Build an LLMService whose fake client yields the given chunks and records kwargs."""

    captured: dict = {}

    async def create(**kwargs):
        captured.update(kwargs)

        async def _stream():
            for chunk in chunks:
                yield chunk

        return _stream()

    client = MagicMock()
    client.chat.completions.create = create

    service = LLMService(base_url="http://mock-llm:7001/v1")
    service._client = client
    return service, captured


def _build_service_rounds(chunks_per_round):
    """Build an LLMService whose fake client serves the given chunks per round.

    Each element of ``chunks_per_round`` is one assistant turn: the list of fake
    chunks that round's stream yields. The mock records a snapshot of the
    ``messages`` list per round, so tests can assert on how the conversation
    grows without aliasing the list the service mutates in place.
    """
    sent: list[list[dict]] = []

    async def create(**kwargs):
        sent.append(list(kwargs["messages"]))
        round_chunks = chunks_per_round[len(sent) - 1]

        async def _stream():
            for chunk in round_chunks:
                yield chunk

        return _stream()

    client = MagicMock()
    client.chat.completions.create = create

    service = LLMService(base_url="http://mock-llm:7001/v1")
    service._client = client
    return service, sent


async def _collect(service, message_list, domain_agent):
    """Drain stream_chat into a list of internal chunk dicts."""
    chunks = []
    async for chunk in service.stream_chat(message_list=message_list, domain_agent=domain_agent):
        chunks.append(chunk)
    return chunks


def _messages():
    """A conversation with one user turn, one assistant turn carrying reasoning, and a new user turn."""
    return [
        Message(id="1", role=Role.USER, content="hello", timestamp=1),
        Message(id="2", role=Role.ASSISTANT, content="hi there", timestamp=2, reasoning="I said hi"),
        Message(id="3", role=Role.USER, content="ok", timestamp=3),
    ]


def _agent(thinking_level=None):
    """An agent carrying the given thinking level, or default model settings when None."""
    model_settings = (
        ChatModelSettings(thinking_level=thinking_level)
        if thinking_level is not None
        else ChatModelSettings()
    )
    return Agent(system_prompt="sys", tools=[], model_settings=model_settings)


def _agent_with_tools(tools, thinking_level=None):
    """An agent carrying the given tools, or default model settings when None."""
    model_settings = (
        ChatModelSettings(thinking_level=thinking_level)
        if thinking_level is not None
        else ChatModelSettings()
    )
    return Agent(system_prompt="sys", tools=tools, model_settings=model_settings)


def _tool_call_delta(id, name, arguments, index):
    """A fake tool-call fragment shaped like the SDK's ``ChoiceDeltaToolCall``.

    The real SDK type makes ``index`` a required int and leaves ``id`` and
    ``function`` optional; the fake mirrors that. ``index`` is required here too,
    so a fragment can never silently join the call it was not meant for.
    """
    return SimpleNamespace(index=index, id=id, function=SimpleNamespace(name=name, arguments=arguments))


def _tool_call_chunk(*fragments):
    """A fake stream chunk whose delta carries the given tool-call fragments."""
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=None, reasoning_content=None, tool_calls=list(fragments)))]
    )


@pytest.mark.asyncio
async def test_stream_chat_passes_reasoning_effort_from_domain_settings() -> None:
    """Test that the domain thinking level is sent upstream as ``reasoning_effort``.

    oMLX accepts a top-level ``reasoning_effort`` on the chat-completion request.
    The app sends it explicitly on every request, so behaviour does not depend on
    the server's own default.
    """
    service, captured = _build_service([_chunk(content="84", reasoning=None)])

    await _collect(service, _messages(), _agent(thinking_level=ThinkingLevel.LOW))

    assert captured["reasoning_effort"] == "low"
    assert captured["stream"] is True


@pytest.mark.asyncio
async def test_stream_chat_uses_default_thinking_level_when_unset() -> None:
    """Test that an agent without explicit model settings sends the app default level."""
    service, captured = _build_service([_chunk(content="84", reasoning=None)])

    await _collect(service, _messages(), _agent())

    assert captured["reasoning_effort"] == "high"


@pytest.mark.asyncio
async def test_stream_chat_sends_assistant_reasoning_in_history() -> None:
    """Test that assistant turns' reasoning is sent back in ``reasoning_content``.

    The task requires a deliberate choice here, noted in a code comment in
    llm_service.py: prior assistant turns carry their reasoning in the field oMLX
    expects (``reasoning_content``), never mixed into ``content``. ``preserve_thinking``
    is left at the server default and no ``chat_template_kwargs`` is sent.
    """
    service, captured = _build_service([_chunk(content="84", reasoning=None)])

    await _collect(service, _messages(), _agent())

    sent = captured["messages"]
    # System prompt first, then the history (excluding the last user message),
    # then the current user query.
    assert sent[0]["role"] == "system"
    assert sent[1] == {"role": "user", "content": "hello"}
    assert sent[2]["role"] == "assistant"
    assert sent[2]["content"] == "hi there"
    # The assistant turn's reasoning travels in its own field, never mixed into
    # the answer text.
    assert sent[2]["reasoning_content"] == "I said hi"
    assert sent[3] == {"role": "user", "content": "ok"}


@pytest.mark.asyncio
async def test_stream_chat_omits_reasoning_content_when_absent() -> None:
    """Test that a delta without reasoning produces an internal chunk without the field.

    The internal chunk contract is that ``reasoning_content`` is present only when
    non-empty; the adapter must not invent an empty field on answer-only deltas.
    """
    service, _captured = _build_service([
        _chunk(content="84", reasoning=None),
        _chunk(content="", reasoning=None),
    ])

    chunks = await _collect(service, _messages(), _agent())

    assert len(chunks) == 2
    for chunk in chunks:
        delta = chunk["choices"][0]["delta"]
        assert "reasoning_content" not in delta
    # Content is always present, possibly empty (oMLX sends an empty leading
    # content delta at stream start).
    assert chunks[0]["choices"][0]["delta"]["content"] == "84"
    assert chunks[1]["choices"][0]["delta"]["content"] == ""


@pytest.mark.asyncio
async def test_stream_chat_yields_reasoning_content_deltas() -> None:
    """Test that reasoning deltas from oMLX are passed through to the caller.

    During the thinking phase oMLX puts tokens in ``reasoning_content`` with
    ``content=None``. The adapter must surface both fields so ChatService can emit
    thought events without any string parsing.
    """
    service, _captured = _build_service([
        _chunk(content=None, reasoning="I should"),
        _chunk(content=None, reasoning=" think"),
        _chunk(content="84", reasoning=None),
    ])

    chunks = await _collect(service, _messages(), _agent())

    reasoning_parts = [
        chunk["choices"][0]["delta"].get("reasoning_content")
        for chunk in chunks
        if "reasoning_content" in chunk["choices"][0]["delta"]
    ]
    content_parts = [chunk["choices"][0]["delta"]["content"] for chunk in chunks]

    assert reasoning_parts == ["I should", " think"]
    # Empty content is normalised to the empty string, as before.
    assert content_parts == ["", "", "84"]


def _fake_search_tool(received):
    """Build a fake async tool that records its calls and returns a fixed result.

    The real tools in ``app.services.tools`` take the framework context as their
    first argument and never read it; the fake mirrors that shape.
    """

    async def fake_search(ctx, question: str) -> str:
        """Search the document for the given question.

        :param question: The question to search for.
        """
        received.append((ctx, question))
        return "SEARCH_RESULT"

    return fake_search


@pytest.mark.asyncio
async def test_stream_chat_executes_tool_calls_and_continues_with_result() -> None:
    """Test that a tool call is executed and its result goes back to the model.

    oMLX delivers the tool call as one complete fragment in a round, then closes
    the round with an empty delta chunk. The adapter must accumulate the call,
    execute it, append the assistant and tool turns to the conversation, and
    stream the next round — which carries the final answer.
    """
    received: list[tuple] = []
    agent = _agent_with_tools([_fake_search_tool(received)])

    round_one = [
        _chunk(content=None, reasoning="I need to search the document."),
        _tool_call_chunk(
            _tool_call_delta(id="call_1", name="fake_search", arguments='{"question": "remaining color"}', index=0)
        ),
        _tool_call_chunk(),  # oMLX's closing chunk: empty delta keys, finish_reason set
    ]
    round_two = [
        _chunk(content="The remaining color is index 0.", reasoning=None),
        _tool_call_chunk(),  # trailing empty chunk, as oMLX sends after finish_reason
    ]
    service, sent = _build_service_rounds([round_one, round_two])

    chunks = await _collect(service, _messages(), agent)

    # The tool ran with the merged arguments and the framework context as first arg.
    assert received == [(None, "remaining color")]
    # Round two's request carries the assistant tool-call turn and its result.
    assert sent[1][-2]["role"] == "assistant"
    assert sent[1][-2]["content"] == ""
    assert sent[1][-2]["reasoning_content"] == "I need to search the document."
    assert sent[1][-2]["tool_calls"] == [
        {
            "id": "call_1",
            "type": "function",
            "function": {"name": "fake_search", "arguments": '{"question": "remaining color"}'},
        }
    ]
    assert sent[1][-1] == {"role": "tool", "tool_call_id": "call_1", "content": "SEARCH_RESULT"}
    # The second round's deltas are surfaced to the caller unchanged.
    assert chunks[0]["choices"][0]["delta"]["reasoning_content"] == "I need to search the document."
    assert chunks[3]["choices"][0]["delta"]["content"] == "The remaining color is index 0."


@pytest.mark.asyncio
async def test_stream_chat_merges_tool_call_fragments_keyed_by_index() -> None:
    """Test that argument fragments from parallel tool calls are merged by index.

    oMLX can interleave fragments of two in-flight calls, keyed by the ``index``
    it assigns each. The adapter must merge fragments per key, execute both calls
    in index order, and send the tool results back in that same order.
    """
    received: list[tuple] = []
    agent = _agent_with_tools([_fake_search_tool(received)])

    round_one = [
        _tool_call_chunk(_tool_call_delta(id="call_0", name="fake_search", arguments='{"question": "', index=0)),
        _tool_call_chunk(_tool_call_delta(id="call_1", name="fake_search", arguments='{"question": "second"}', index=1)),
        _tool_call_chunk(_tool_call_delta(id=None, name="", arguments="first\"}", index=0)),  # continuation of call_0
    ]
    round_two = [_chunk(content="Both done.", reasoning=None)]
    service, sent = _build_service_rounds([round_one, round_two])

    await _collect(service, _messages(), agent)

    assert received == [(None, "first"), (None, "second")]
    assert sent[1][-3]["role"] == "assistant"
    assert [call["id"] for call in sent[1][-3]["tool_calls"]] == ["call_0", "call_1"]
    assert sent[1][-3]["tool_calls"][0]["function"]["arguments"] == '{"question": "first"}'
    assert sent[1][-3]["tool_calls"][1]["function"]["arguments"] == '{"question": "second"}'
    assert sent[1][-2] == {"role": "tool", "tool_call_id": "call_0", "content": "SEARCH_RESULT"}
    assert sent[1][-1] == {"role": "tool", "tool_call_id": "call_1", "content": "SEARCH_RESULT"}


@pytest.mark.asyncio
async def test_stream_chat_falls_back_to_last_seen_index_without_delta_index() -> None:
    """Test that fragments without an ``index`` continue the call seen last.

    Some servers omit the index on tool-call fragments; the adapter then merges
    each fragment into the call whose id was seen last, instead of starting a new
    call per fragment.
    """
    received: list[tuple] = []
    agent = _agent_with_tools([_fake_search_tool(received)])

    fragment_a = SimpleNamespace(id="call_1", function=SimpleNamespace(name="fake_search", arguments='{"question": "a'))
    fragment_b = SimpleNamespace(id=None, function=SimpleNamespace(name="", arguments="b\"}"))
    round_one = [_tool_call_chunk(fragment_a), _tool_call_chunk(fragment_b)]
    round_two = [_chunk(content="Done.", reasoning=None)]
    service, sent = _build_service_rounds([round_one, round_two])

    await _collect(service, _messages(), agent)

    assert received == [(None, "ab")]
    assert sent[1][-2]["role"] == "assistant"
    assert sent[1][-2]["tool_calls"][0]["id"] == "call_1"
    assert sent[1][-2]["tool_calls"][0]["function"]["arguments"] == '{"question": "ab"}'


@pytest.mark.asyncio
async def test_stream_chat_raises_when_the_model_requests_an_unknown_tool() -> None:
    """Test that a tool name the agent does not carry raises, and is not swallowed.

    The error must surface to the caller: ``stream_chat`` logs and re-raises, so
    the SSE layer can turn it into an ``error`` event instead of a silent stop.
    """
    received: list[tuple] = []
    agent = _agent_with_tools([_fake_search_tool(received)])

    round_one = [
        _tool_call_chunk(_tool_call_delta(id="call_1", name="unknown_tool", arguments='{"question": "x"}', index=0)),
    ]
    service, _sent = _build_service_rounds([round_one])

    with pytest.raises(ValueError, match="unknown_tool"):
        await _collect(service, _messages(), agent)

    assert received == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])