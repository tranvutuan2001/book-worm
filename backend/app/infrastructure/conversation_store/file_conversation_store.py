"""File-based conversation store: one JSON file per conversation on the local filesystem."""
import logging
from pathlib import Path

from app.domain.entity.conversation import Conversation
from app.util.exceptions import ConversationStorageError

logger = logging.getLogger(__name__)


class FileConversationStore:
    """Stores conversations as JSON files on the local filesystem."""

    def __init__(self, storage_path: Path) -> None:
        self._storage_path = storage_path

    def save(self, conversation: Conversation) -> None:
        """Write the conversation to a JSON file under its id.

        Creates the storage directory if it does not exist.
        """
        try:
            self._storage_path.mkdir(parents=True, exist_ok=True)

            file_path = self._storage_path / f"{conversation.id}.json"
            file_path.write_text(conversation.model_dump_json())

            logger.info(f"Stored conversation {conversation.id} with {len(conversation.message_list)} messages")
        except OSError as exc:
            logger.error(f"Failed to store conversation {conversation.id}", exc_info=True)
            raise ConversationStorageError("Could not save conversation") from exc

    def list_all(self) -> list[Conversation]:
        """Return every conversation stored on disk.

        A missing storage directory reads as an empty store, never an error: there
        is simply nothing stored yet.
        """
        if not self._storage_path.exists():
            return []

        conversations = []
        for file_path in self._storage_path.glob("*.json"):
            conversation = Conversation.model_validate_json(file_path.read_text())
            conversations.append(conversation)

        logger.info(f"Listed {len(conversations)} conversation(s)")
        return conversations

    def get(self, conversation_id: str) -> Conversation | None:
        """Return the conversation stored under the given id, or none when there is no file for it."""
        file_path = self._storage_path / f"{conversation_id}.json"
        if not file_path.exists():
            return None

        conversation = Conversation.model_validate_json(file_path.read_text())
        logger.info(f"Retrieved conversation {conversation_id} with {len(conversation.message_list)} messages")
        return conversation