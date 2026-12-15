"""API test for ``POST /ask/stream``. Needs the backend and oMLX running.

It uploads a document, so it runs only against the address in ``BACKEND_URL`` and never falls back to
the default port, where the user's own library may be served.
"""

import json
import os
import time
from itertools import groupby

import httpx
import pytest

BACKEND_URL = os.environ.get("BACKEND_URL", "")

pytestmark = pytest.mark.skipif(not BACKEND_URL, reason="BACKEND_URL must name a disposable backend")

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


@pytest.fixture(scope="module")
def document_name() -> str:
    """Upload a one-sentence document and wait until it can be asked about."""
    upload = httpx.post(
        f"{BACKEND_URL}/upload",
        files={"file": ("harbour-note.pdf", _PDF, "application/pdf")},
        timeout=60,
    )
    upload.raise_for_status()
    name = upload.json()["document_name"]

    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        documents = httpx.get(f"{BACKEND_URL}/documents", timeout=60).json()["documents"]
        if any(document["name"] == name and document["status"] == "ready" for document in documents):
            return name
        time.sleep(1)
    pytest.fail(f"{name} was not ready within 300 seconds")


def _ask(document_name: str) -> list[tuple[str, dict[str, object]]]:
    """Ask about the document and return every event of the stream, in order."""
    question = {
        "id": "conv_api_test",
        "document_name": document_name,
        "timestamp": 1234567890,
        "thinking_level": "low",
        "message_list": [
            {"id": "1", "role": "user", "content": "Who is the harbour master?", "timestamp": 1234567890}
        ],
    }
    response = httpx.post(f"{BACKEND_URL}/ask/stream", json=question, timeout=600)
    assert response.status_code == 200

    events = []
    for block in response.text.removesuffix("\n\n").split("\n\n"):
        event_line, data_line = block.split("\n")
        events.append((event_line.removeprefix("event: "), json.loads(data_line.removeprefix("data: "))))
    return events


def test_stream_announces_the_check_between_the_draft_and_the_answer(document_name: str) -> None:
    events = _ask(document_name)

    assert [name for name, _ in groupby(name for name, _ in events)] == ["thought", "verifying", "done"]
    assert [data for name, data in events if name == "verifying"] == [{}]
    assert [name for name, _ in events].count("done") == 1
    assert "Ilse Brandt" in str(events[-1][1]["message"])


def test_stream_for_an_unknown_document_is_a_single_error() -> None:
    events = _ask("no-such-document")

    assert [name for name, _ in events] == ["error"]
