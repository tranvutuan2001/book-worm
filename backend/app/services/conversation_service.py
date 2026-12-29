"""
Conversation service — the store-a-conversation use case.

Builds the stored record from a ``StoreConversationCommand`` and hands it to the
``ConversationStore`` protocol, which writes one JSON file per conversation.  The
service owns no storage details of its own; the infrastructure adapter decides how
and where the file goes.

This module has NO dependency on FastAPI; a failed store raises a domain error the
API layer translates into an HTTP response.
"""

import time

from app.domain.entity.conversation import Conversation
from app.domain.protocol.conversation_store import ConversationStore
from app.services.commands.store_conversation_command import StoreConversationCommand


class ConversationService:
    """Stores completed conversation exchanges on this machine."""

    def __init__(self, conversation_store: ConversationStore) -> None:
        self._conversation_store = conversation_store

    def store(self, command: StoreConversationCommand) -> None:
        """Write the exchange carried by the command to durable storage.

        Args:
            command: StoreConversationCommand with the conversation id, document
                name and the full message list to persist.

        Raises:
            ConversationStorageError: If the underlying store fails to write, so a
                failed store fails the turn instead of losing the exchange.
        """
        conversation = Conversation(
            id=command.conversation_id,
            document_name=command.document_name,
            message_list=command.message_list,
            updated_at=int(time.time() * 1000),
        )
        self._conversation_store.save(conversation)