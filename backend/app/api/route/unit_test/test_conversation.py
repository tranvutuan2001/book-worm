"""Unit tests for the conversation route (list and read)."""

from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.route.conversation import router
from app.container import container
from app.domain.entity.conversation import Conversation
from app.domain.entity.message import Message
from app.domain.enum.role import Role
from app.domain.value_object.citation import Citation
from app.domain.value_object.conversation_summary import ConversationSummary
from app.services.conversation_service import ConversationService


def _summary(conversation_id: str, updated_at: int, first_question: str = "What is this?") -> ConversationSummary:
    return ConversationSummary(
        id=conversation_id,
        document_name=None,
        first_question=first_question,
        updated_at=updated_at,
    )


def _conversation(conversation_id: str) -> Conversation:
    return Conversation(
        id=conversation_id,
        document_name=None,
        message_list=[
            Message(id="msg_1", role=Role.USER, content="What is this?", timestamp=1234567890),
            Message(
                id="msg_2",
                role=Role.ASSISTANT,
                content="It is a test.",
                timestamp=1234567891,
                reasoning="thinking",
                citations=[Citation(page=5, text="the answer is 42")],
            ),
        ],
        updated_at=1234567890,
    )


@pytest.fixture
def conversation_service() -> Iterator[MagicMock]:
    """Stand in for the conversation service behind the route."""
    service = MagicMock(spec=ConversationService)
    container.wire(modules=["app.api.route.conversation"])
    with container.conversation_service.override(service):
        yield service
    container.unwire()


@pytest.fixture
def client(conversation_service: MagicMock) -> TestClient:
    app = FastAPI()
    app.include_router(router)
    return TestClient(app)


def test_list_returns_200_with_summaries_newest_first(client: TestClient, conversation_service: MagicMock) -> None:
    conversation_service.list_conversations.return_value = [
        _summary("conv_b", 2_000_000, first_question="Where is the harbour?"),
        _summary("conv_a", 1_000_000),
    ]

    response = client.get("/conversations")

    assert response.status_code == 200
    body = response.json()
    assert [entry["id"] for entry in body["conversations"]] == ["conv_b", "conv_a"]
    assert [entry["first_question"] for entry in body["conversations"]] == ["Where is the harbour?", "What is this?"]
    for entry in body["conversations"]:
        assert set(entry.keys()) == {"id", "document_name", "first_question", "updated_at"}


def test_list_returns_empty_list_when_no_conversations_stored(client: TestClient, conversation_service: MagicMock) -> None:
    conversation_service.list_conversations.return_value = []

    response = client.get("/conversations")

    assert response.status_code == 200
    assert response.json() == {"conversations": []}


def test_get_returns_200_and_the_whole_record(client: TestClient, conversation_service: MagicMock) -> None:
    conversation_service.get_conversation.return_value = _conversation("conv_deluxe")

    response = client.get("/conversations/conv_deluxe")

    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {"id", "document_name", "message_list", "updated_at"}
    assert body["id"] == "conv_deluxe"
    assert body["document_name"] is None
    assert body["updated_at"] == 1234567890
    assert [message["role"] for message in body["message_list"]] == ["user", "assistant"]
    assert body["message_list"][0]["content"] == "What is this?"
    assert body["message_list"][1]["reasoning"] == "thinking"
    assert body["message_list"][1]["citations"] == [{"page": 5, "text": "the answer is 42"}]


def test_get_returns_404_when_conversation_is_unknown(client: TestClient, conversation_service: MagicMock) -> None:
    conversation_service.get_conversation.return_value = None

    response = client.get("/conversations/conv_missing")

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


def test_get_returns_422_when_id_is_malformed(client: TestClient, conversation_service: MagicMock) -> None:
    response = client.get("/conversations/conv@bad")

    assert response.status_code == 422
    conversation_service.get_conversation.assert_not_called()


def test_get_returns_422_when_id_is_too_long(client: TestClient, conversation_service: MagicMock) -> None:
    response = client.get("/conversations/" + "a" * 251)

    assert response.status_code == 422
    conversation_service.get_conversation.assert_not_called()


def test_get_returns_500_when_the_read_fails(client: TestClient, conversation_service: MagicMock) -> None:
    conversation_service.get_conversation.side_effect = RuntimeError("read failed")

    response = client.get("/conversations/conv_any")

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"


def test_list_returns_500_when_the_read_fails(client: TestClient, conversation_service: MagicMock) -> None:
    conversation_service.list_conversations.side_effect = RuntimeError("read failed")

    response = client.get("/conversations")

    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"