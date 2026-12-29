"""File-based conversation store: writes one JSON file per conversation on disk."""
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