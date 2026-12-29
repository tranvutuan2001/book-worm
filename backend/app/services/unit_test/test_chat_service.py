"""Unit tests for ChatService: document validation, and cleaning of the
verification step's output.

Two user-facing invariants are protected here:

* The message a not-found document produces is generic — it never reveals the file
  name or the storage directory.
* The verification step's raw output is shown to the user as the answer, so a leading
  meta-label the model may add (for example "Verified answer:") is stripped before the
  text is displayed or stored.
"""

from unittest.mock import AsyncMock, MagicMock

import pytest

from app.domain.entity.message import Message
from app.domain.enum.role import Role
from app.infrastructure.llm_connector.llm_service import LLMService
from app.services.chat_service import ChatService, _strip_verification_meta
from app.util.exceptions import DocumentNotFoundError


def _service_with_store(tmp_path, monkeypatch) -> ChatService:
    """A ChatService whose document store points at the given (empty) directory."""
    setting = MagicMock()
    setting.data_storage_path = tmp_path
    monkeypatch.setattr("app.services.chat_service.app_setting", setting)
    return ChatService(MagicMock(), MagicMock())


def test_a_missing_document_is_reported_without_revealing_where_it_was_looked_for(
    tmp_path, monkeypatch
) -> None:
    """The error names no file and no directory, only that the document is absent."""
    service = _service_with_store(tmp_path, monkeypatch)

    with pytest.raises(DocumentNotFoundError) as caught:
        service._validate_document("no-such-file.pdf")

    message = str(caught.value)
    assert "no-such-file.pdf" not in message
    assert str(tmp_path) not in message
    assert message == "Document not found"


def test_a_missing_document_name_is_reported_so(tmp_path, monkeypatch) -> None:
    """An empty document name is a distinct, equally generic message."""
    service = _service_with_store(tmp_path, monkeypatch)

    with pytest.raises(DocumentNotFoundError) as caught:
        service._validate_document("")

    assert str(caught.value) == "Document name is required"


# ------------------------------------------------------------------
# Verification-output cleaning: the displayed answer must never be
# verification meta-commentary.
# ------------------------------------------------------------------


class TestStripVerificationMeta:
    """The deterministic safety net that removes a leading verification meta-label."""

    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("Verified answer: The title is 'Book Worm'.", "The title is 'Book Worm'."),
            ("verified answer: The title is X.", "The title is X."),
            ("Fact-checked answer: The title is X.", "The title is X."),
            ("Final answer: The title is X.", "The title is X."),
            ("Here is the verified answer: The title is X.", "The title is X."),
            ("The verified answer is: The title is X.", "The title is X."),
            ("The title is X.", "The title is X."),
            ("", ""),
        ],
    )
    def test_strips_a_leading_meta_label(self, raw: str, expected: str) -> None:
        assert _strip_verification_meta(raw) == expected

    def test_strips_the_label_and_trims_surrounding_whitespace(self) -> None:
        assert _strip_verification_meta("  Verified answer:  X.  ") == "X."

    def test_leaves_a_label_that_only_appears_mid_sentence(self) -> None:
        # Only a *leading* label is meta-commentary; the same words inside an answer
        # are left untouched.
        raw = "The phrase Verified answer: appears in the document."
        assert _strip_verification_meta(raw) == raw

    def test_does_not_strip_a_plain_sentence_that_mentions_answer(self) -> None:
        # "answer" alone is not a meta-label, so an ordinary sentence is preserved.
        raw = "The answer to the question is forty-two."
        assert _strip_verification_meta(raw) == raw


def _service_with_mock_llm(raw_output: str) -> ChatService:
    """A ChatService whose verification call returns exactly ``raw_output``."""
    mock_llm = AsyncMock(spec=LLMService)
    mock_llm.agent_complete_chat = AsyncMock(return_value=raw_output)
    return ChatService(mock_llm, MagicMock())


@pytest.mark.asyncio
async def test_verify_answer_strips_a_leading_meta_label() -> None:
    """When the model prefixes its output with a meta-label, the user never sees it."""
    service = _service_with_mock_llm("Verified answer: The title is 'Book Worm'.")
    messages = [Message(id="1", role=Role.USER, content="What is the title?", timestamp=123)]

    result = await service._verify_answer(messages, "draft text", [])

    assert result == "The title is 'Book Worm'."
    assert not result.startswith("Verified")


@pytest.mark.asyncio
async def test_verify_answer_leaves_a_clean_answer_untouched() -> None:
    """An answer with no meta-label is passed through unchanged."""
    service = _service_with_mock_llm("The title is 'Book Worm'.")
    messages = [Message(id="1", role=Role.USER, content="What is the title?", timestamp=123)]

    result = await service._verify_answer(messages, "draft text", [])

    assert result == "The title is 'Book Worm'."