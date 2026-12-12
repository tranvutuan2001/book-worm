from pydantic import BaseModel, Field


class Citation(BaseModel):
    """A citation pointing to a specific passage in a document."""

    page: int = Field(description="The 1-indexed page number where the passage appears")
    text: str = Field(description="The exact passage text that was cited")