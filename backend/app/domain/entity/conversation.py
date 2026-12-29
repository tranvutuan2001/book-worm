from pydantic import BaseModel, Field

from app.domain.entity.message import Message


class Conversation(BaseModel):
    """A stored conversation: the whole exchange, as it is written to disk."""

    id: str = Field(
        description="The conversation's unique identifier, matching the id the client sends",
        example="conv_123",
    )
    document_name: str | None = Field(
        default=None,
        description="Name of the document the conversation is about, null when none was selected",
        example="sample_document",
    )
    message_list: list[Message] = Field(
        default_factory=list,
        description="The conversation's messages, in order, user and assistant turns",
    )
    updated_at: int = Field(
        description="Unix milliseconds, the server clock at save time",
        example=1674567890,
    )