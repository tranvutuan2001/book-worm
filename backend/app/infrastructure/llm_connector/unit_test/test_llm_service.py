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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])