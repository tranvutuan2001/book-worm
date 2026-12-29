from dataclasses import dataclass


@dataclass(frozen=True)
class GetConversationCommand:
    """Command to read one stored conversation by its id."""

    conversation_id: str