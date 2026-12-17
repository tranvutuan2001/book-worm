from pydantic import BaseModel, Field, field_validator
from app.domain.entity.message import Message
from app.domain.enum.thinking_level import ThinkingLevel


class AskRequest(BaseModel):
    """Payload for the /ask endpoint."""
    id: str = Field(
        description="Unique identifier for the conversation",
        pattern=r"^[A-Za-z0-9_-]+$",
        max_length=250,
        example="conv_123",
    )
    message_list: list[Message] = Field(
        min_length=1,
        description="List of messages in the conversation",
    )
    timestamp: int = Field(description="Unix timestamp when conversation was created", example=1674567890)
    document_name: str | None = Field(
        default=None,
        description="Name of the document to query",
        example="sample_document"
    )
    thinking_level: ThinkingLevel = Field(
        default=ThinkingLevel.HIGH,
        description="How much reasoning the model performs before answering",
    )

    @field_validator("message_list")
    @classmethod
    def _reject_blank_questions(cls, message_list: list[Message]) -> list[Message]:
        """A question is text a person meant to send, so blank turns are refused."""
        for message in message_list:
            if not message.content.strip():
                raise ValueError("Message content must not be blank")
        return message_list
