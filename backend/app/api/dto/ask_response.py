from pydantic import BaseModel, Field
from app.domain.value_object.citation import Citation


class AskResponse(BaseModel):
    """Successful response returned by the ``POST /ask`` endpoint."""
    message: str = Field(
        description="AI-generated answer based on document content",
        example="The main theme of this document is...",
    )
    conversation_id: str = Field(
        description="Conversation identifier",
        example="a27z",
    )
    timestamp: int = Field(
        description="Response timestamp (Unix ms)",
        example=1710000000000,
    )
    citations: list[Citation] = Field(
        default_factory=list,
        description="List of citations used in the answer",
    )
