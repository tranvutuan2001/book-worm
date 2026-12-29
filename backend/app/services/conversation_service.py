"""
Conversation service — the store-and-read-conversation use cases.

Builds the stored record from a ``StoreConversationCommand`` and hands it to the
``ConversationStore`` protocol, which writes one JSON file per conversation.  The
read side lists every stored conversation as a summary, most recent first, and
returns one whole exchange by id.  The service owns no storage details of its own;
the infrastructure adapter decides how and where the files go.

This module has NO dependency on FastAPI; a failed store raises a domain error the
API layer translates into an HTTP response.
"""

import time

from app.domain.entity.conversation import Conversation
from app.domain.enum.role import Role
from app.domain.protocol.conversation_store import ConversationStore
from app.domain.value_object.conversation_summary import ConversationSummary
from app.services.commands.get_conversation_command import GetConversationCommand
from app.services.commands.list_conversations_command import ListConversationsCommand
from app.services.commands.store_conversation_command import StoreConversationCommand


class ConversationService:
    """Stores completed conversation exchanges on this machine and reads them back."""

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

    async def list_conversations(self, command: ListConversationsCommand) -> list[ConversationSummary]:
        """Return a summary of every stored conversation, most recent first.

        Each summary carries the id, document name, first question and last update
        time, so a list endpoint can render entries without the whole exchange.

        Args:
            command: ListConversationsCommand with no fields — listing takes no
                input, the store hands back everything it holds.
        """
        summaries = [self._to_summary(conversation) for conversation in self._conversation_store.list_all()]
        summaries.sort(key=lambda summary: summary.updated_at, reverse=True)
        return summaries

    async def get_conversation(self, command: GetConversationCommand) -> Conversation | None:
        """Return the stored conversation under the given id, or none when there is no such one.

        Args:
            command: GetConversationCommand with the id of the conversation to read.
        """
        return self._conversation_store.get(command.conversation_id)

    @staticmethod
    def _to_summary(conversation: Conversation) -> ConversationSummary:
        """Compress a stored conversation down to the one line a list entry shows."""
        first_question = next(
            (message.content for message in conversation.message_list if message.role == Role.USER),
            "",
        )
        return ConversationSummary(
            id=conversation.id,
            document_name=conversation.document_name,
            first_question=first_question,
            updated_at=conversation.updated_at,
        )