from typing import Protocol

from app.domain.entity.conversation import Conversation


class ConversationStore(Protocol):
    """Contract for persisting a conversation, defined by the domain.

    The domain dictates what it needs — a stored conversation written and read
    back by id — not how it is implemented. The infrastructure layer provides the
    concrete adapter.
    """

    def save(self, conversation: Conversation) -> None:
        """Write the conversation to durable storage under its id.

        Raises a domain storage error when the write fails, so a failed store can
        fail the turn instead of being lost silently.
        """
        ...