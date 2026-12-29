"""
conversation_store — public package interface
============================================

All code **outside** this package must interact with conversation storage exclusively
through the :class:`FileConversationStore` adapter.
"""

from app.infrastructure.conversation_store.file_conversation_store import FileConversationStore

__all__ = [
    "FileConversationStore",
]