from pydantic import BaseModel, Field

from app.domain.value_object.conversation_summary import ConversationSummary


class ConversationsResponse(BaseModel):
    """Returned by the ``GET /conversations`` endpoint."""

    conversations: list[ConversationSummary] = Field(
        description="All stored conversations, most recent first",
    )