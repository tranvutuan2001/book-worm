"""API test for ``GET /conversations`` and ``GET /conversations/{id}``.

It seeds one exchange by asking a question, then reads it back through both endpoints.
It runs only against the address in ``BACKEND_URL`` and never falls back to the default
port, where the user's own library may be served.
"""

import os
import time
import uuid

import httpx
import pytest

BACKEND_URL = os.environ.get("BACKEND_URL", "")

pytestmark = pytest.mark.skipif(not BACKEND_URL, reason="BACKEND_URL must name a disposable backend")

# A one-sentence document, just enough for the question to have something to retrieve.
_TEXT = b"BT /F1 11 Tf 50 780 Td (The harbour master of Veldmoor is Ilse Brandt.) Tj ET"
_PDF = b"""%%PDF-1.4
1 0 obj
<< /Type /Catalog /Pages 2 0 R >>
endobj
2 0 obj
<< /Type /Pages /Kids [3 0 R] /Count 1 >>
endobj
3 0 obj
<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R
   /Resources << /Font << /F1 5 0 R >> >> >>
endobj
4 0 obj
<< /Length %d >>
stream
%s
endstream
endobj
5 0 obj
<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>
endobj
trailer
<< /Root 1 0 R >>
%%%%EOF
""" % (len(_TEXT), _TEXT)


def _wait_until_ready(name: str) -> None:
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        documents = httpx.get(f"{BACKEND_URL}/documents", timeout=60).json()["documents"]
        if any(document["name"] == name and document["status"] == "ready" for document in documents):
            return
        time.sleep(1)
    pytest.fail(f"{name} was not ready within 300 seconds")


@pytest.fixture(scope="module")
def conversation_id() -> str:
    """Upload a one-sentence document, ask one question, and return the id it was stored under."""
    upload = httpx.post(
        f"{BACKEND_URL}/upload",
        files={"file": ("harbour-note.pdf", _PDF, "application/pdf")},
        timeout=60,
    )
    upload.raise_for_status()
    name = upload.json()["document_name"]
    _wait_until_ready(name)

    asked_id = f"conv_api_{uuid.uuid4().hex}"
    question = {
        "id": asked_id,
        "document_name": name,
        "timestamp": int(time.time() * 1000),
        "message_list": [
            {"id": "msg_1", "role": "user", "content": "Who is the harbour master?", "timestamp": int(time.time() * 1000)}
        ],
    }
    asked = httpx.post(f"{BACKEND_URL}/ask", json=question, timeout=600)
    asked.raise_for_status()
    assert asked.json()["conversation_id"] == asked_id

    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        listed = httpx.get(f"{BACKEND_URL}/conversations", timeout=60).json()["conversations"]
        if any(entry["id"] == asked_id for entry in listed):
            return asked_id
        time.sleep(1)
    pytest.fail(f"{asked_id} did not appear in the conversation list within 30 seconds")


def test_list_returns_the_stored_conversation_as_a_summary(conversation_id: str) -> None:
    listed = httpx.get(f"{BACKEND_URL}/conversations", timeout=60).json()["conversations"]

    entry = next(item for item in listed if item["id"] == conversation_id)
    assert set(entry.keys()) == {"id", "document_name", "first_question", "updated_at"}
    assert entry["first_question"] == "Who is the harbour master?"
    assert isinstance(entry["updated_at"], int)


def test_get_returns_the_whole_exchange(conversation_id: str) -> None:
    body = httpx.get(f"{BACKEND_URL}/conversations/{conversation_id}", timeout=60).json()

    assert set(body.keys()) == {"id", "document_name", "message_list", "updated_at"}
    assert body["id"] == conversation_id
    roles = [message["role"] for message in body["message_list"]]
    assert "user" in roles and "assistant" in roles


def test_get_returns_404_when_conversation_is_unknown() -> None:
    response = httpx.get(f"{BACKEND_URL}/conversations/conv_does_not_exist", timeout=60)

    assert response.status_code == 404
    assert response.json()["detail"] == "Conversation not found"


def test_get_returns_422_when_id_is_malformed() -> None:
    response = httpx.get(f"{BACKEND_URL}/conversations/conv@bad", timeout=60)

    assert response.status_code == 422