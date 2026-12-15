from enum import StrEnum

class ThinkingLevel(StrEnum):
    """How much reasoning the model performs before answering."""
    OFF = "off"
    LOW = "low"
    HIGH = "high"
    XHIGH = "xhigh"