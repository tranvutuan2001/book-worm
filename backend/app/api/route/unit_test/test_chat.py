"""Unit tests for the chat route."""

from collections.abc import AsyncGenerator, Iterator
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.route.chat import router
from app.container import container
from app.services.chat_service import ChatService

_QUESTION = {
    "id": "conv_123",
    "document_name": "harbour-guide",
    "timestamp": 1234567890,
    "message_list": [
        {"id": "1", "role": "user", "content": "Who is the harbour master?", "timestamp": 1234567890}
    ],
}


async def _stream_of(events: list[dict[str, object]]) -> AsyncGenerator[dict[str, object], None]:
    for event in events:
        yield event


@pytest.fixture
def chat_service() -> Iterator[MagicMock]:
    """Stand in for the chat service behind the route."""
    service = MagicMock(spec=ChatService)
    container.wire(modules=["app.api.route.chat"])
    with container.chat_service.override(service):
        yield service
    container.unwire()


@pytest.fixture
def client(chat_service: MagicMock) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_ask_stream_tells_the_client_that_the_check_has_started(
    client: TestClient, chat_service: MagicMock
) -> None:
    chat_service.stream_chat.return_value = _stream_of([
        {"type": "thought", "data": {"delta": "Ilse Brandt"}},
        {"type": "verifying", "data": {}},
        {"type": "done", "data": {"message": "Ilse Brandt"}},
    ])

    response = client.post("/ask/stream", json=_QUESTION)

    assert response.status_code == 200
    assert response.text == (
        'event: thought\ndata: {"delta": "Ilse Brandt"}\n\n'
        "event: verifying\ndata: {}\n\n"
        'event: done\ndata: {"message": "Ilse Brandt"}\n\n'
    )


def test_ask_stream_never_sends_unchecked_text_as_a_message(
    client: TestClient, chat_service: MagicMock
) -> None:
    chat_service.stream_chat.return_value = _stream_of([
        {"type": "message", "data": {"delta": "unchecked"}},
        {"type": "done", "data": {"message": "checked"}},
    ])

    response = client.post("/ask/stream", json=_QUESTION)

    assert response.text == 'event: done\ndata: {"message": "checked"}\n\n'
