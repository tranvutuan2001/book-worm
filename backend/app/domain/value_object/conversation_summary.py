from pydantic import BaseModel, Field


class ConversationSummary(BaseModel):
    """One entry of a conversation list: the metadata a list needs, without the exchange."""

    id: str = Field(
        description="The conversation's unique identifier",
        examples=["conv_123"],
    )
    document_name: str | None = Field(
        default=None,
        description="Name of the document the conversation is about, null when none was selected",
        examples=["sample_document"],
    )
    first_question: str = Field(
        description="The content of the conversation's first user message",
        examples=["What is this?"],
    )
    updated_at: int = Field(
        description="Unix milliseconds, the server clock at the last save",
        examples=[1674567890],
    )