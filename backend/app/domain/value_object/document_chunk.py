from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    """A chunk of text from a document, with page information."""

    text: str = Field(description="The text content of the chunk")
    page: int = Field(description="The 1-indexed page number where this chunk appears")

    def __str__(self) -> str:
        """Return a string representation showing the text and page."""
        return f"[Page {self.page}] {self.text[:100]}..." if len(self.text) > 100 else f"[Page {self.page}] {self.text}"