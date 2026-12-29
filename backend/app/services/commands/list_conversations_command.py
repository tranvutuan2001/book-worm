from dataclasses import dataclass


@dataclass(frozen=True)
class ListConversationsCommand:
    """Command to list stored conversations, most recent first."""