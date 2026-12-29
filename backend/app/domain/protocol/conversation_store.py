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

    def list_all(self) -> list[Conversation]:
        """Return every conversation in storage, in whatever order the store reads.

        An empty storage yields an empty list, never None: a caller can ask for
        "all" without checking whether anything was ever stored.
        """
        ...

    def get(self, conversation_id: str) -> Conversation | None:
        """Return the conversation stored under the given id, or None when there is none.

        A missing id is not an error: the caller decides how to present "no such
        conversation" once it knows the id was well formed.
        """
        ...