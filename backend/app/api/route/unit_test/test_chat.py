"""Unit tests for the chat route."""

from collections.abc import AsyncGenerator, Iterator
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.route.chat import router
from app.container import container
from app.services.chat_service import ChatService
from app.util.exceptions import DocumentNotFoundError, LLMError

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


def test_ask_when_the_model_is_down_returns_a_generic_error(
    client: TestClient, chat_service: MagicMock
) -> None:
    chat_service.ask.side_effect = LLMError("Connection refused by the model server at 10.0.0.5:7001")

    response = client.post("/ask", json=_QUESTION)

    assert response.status_code == 502
    assert response.json()["detail"] == "Failed to generate answer. Please try again."
    assert "10.0.0.5" not in response.text


def test_ask_when_an_unexpected_error_occurs_returns_a_generic_error(
    client: TestClient, chat_service: MagicMock
) -> None:
    chat_service.ask.side_effect = RuntimeError("trace of the internal failure")

    response = client.post("/ask", json=_QUESTION)

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert "trace of the internal failure" not in response.text


def test_ask_stream_when_the_service_fails_reports_a_generic_error(
    client: TestClient, chat_service: MagicMock
) -> None:
    chat_service.stream_chat.side_effect = LLMError("Connection refused by the model server at 10.0.0.5:7001")

    response = client.post("/ask/stream", json=_QUESTION)

    assert response.status_code == 200
    assert response.text == (
        'event: error\n'
        'data: {"message": "An error occurred while processing your request."}\n\n'
    )
    assert "10.0.0.5" not in response.text


def test_ask_when_the_document_is_missing_returns_a_generic_error_without_the_path(
    client: TestClient, chat_service: MagicMock
) -> None:
    chat_service.ask.side_effect = DocumentNotFoundError(
        "Document 'sample.pdf' not found at /data/storage/abc123/sample.pdf"
    )

    response = client.post("/ask", json=_QUESTION)

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found"
    assert "/data/storage" not in response.text


def test_ask_rejects_an_id_longer_than_250_characters(
    client: TestClient, chat_service: MagicMock
) -> None:
    response = client.post("/ask", json={**_QUESTION, "id": "a" * 251})

    assert response.status_code == 422
    chat_service.ask.assert_not_called()


def test_ask_rejects_an_empty_message_list(
    client: TestClient, chat_service: MagicMock
) -> None:
    response = client.post("/ask", json={**_QUESTION, "message_list": []})

    assert response.status_code == 422
    chat_service.ask.assert_not_called()


def test_ask_rejects_a_question_with_blank_content(
    client: TestClient, chat_service: MagicMock
) -> None:
    response = client.post(
        "/ask",
        json={**_QUESTION, "message_list": [{"id": "1", "role": "user", "content": "   ", "timestamp": 1234567890}]},
    )

    assert response.status_code == 422
    chat_service.ask.assert_not_called()
