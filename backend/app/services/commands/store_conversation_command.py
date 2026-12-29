from dataclasses import dataclass, field

from app.domain.entity.message import Message


@dataclass(frozen=True)
class StoreConversationCommand:
    """Command to store a completed conversation exchange."""

    conversation_id: str
    document_name: str | None
    message_list: list[Message] = field(default_factory=list)