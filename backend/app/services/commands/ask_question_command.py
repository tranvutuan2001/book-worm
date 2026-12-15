from dataclasses import dataclass, field
from app.domain.entity.message import Message
from app.domain.enum.thinking_level import ThinkingLevel
from app.domain.value_object.citation import Citation

@dataclass(frozen=True)
class AskQuestionCommand:
    """Command to ask a question about a document."""
    document_name: str
    messages: list[Message]
    conversation_id: str
    timestamp: int
    citations: list[Citation] = field(default_factory=list)
    thinking_level: ThinkingLevel = ThinkingLevel.HIGH
