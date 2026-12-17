"""Conversation routes (listing and reading the exchanges stored on this machine)."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Path
from dependency_injector.wiring import Provide, inject

from app.api.dto.conversations_response import ConversationsResponse
from app.container import Container
from app.domain.entity.conversation import Conversation
from app.services.commands.get_conversation_command import GetConversationCommand
from app.services.commands.list_conversations_command import ListConversationsCommand
from app.services.conversation_service import ConversationService

logger = logging.getLogger("app.api")

router = APIRouter(tags=["Conversations"])


@router.get(
    "/conversations",
    response_model=ConversationsResponse,
    summary="List stored conversations",
    description=(
        "Return every conversation stored on this machine, most recent first. "
        "Each entry is a summary: the conversation id, document name, first "
        "question and last update time. An empty store yields an empty list."
    ),
)
@inject
async def list_conversations(
    service: ConversationService = Depends(Provide[Container.conversation_service]),
) -> ConversationsResponse:
    logger.info("GET /conversations")
    try:
        summaries = await service.list_conversations(ListConversationsCommand())
        return ConversationsResponse(conversations=summaries)
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Unhandled error in /conversations: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get(
    "/conversations/{conversation_id}",
    response_model=Conversation,
    summary="Read a stored conversation",
    description=(
        "Return the whole exchange stored under the given id: its messages, "
        "each carrying role, content, timestamp, optional reasoning and page "
        "citations. An unknown id yields 404 ``Conversation not found``."
    ),
)
@inject
async def get_conversation(
    conversation_id: str = Path(
        pattern=r"^[A-Za-z0-9_-]+$",
        max_length=250,
        description="The id of the conversation to read, as assigned by the client",
    ),
    service: ConversationService = Depends(Provide[Container.conversation_service]),
) -> Conversation:
    logger.info("GET /conversations/%s", conversation_id)
    try:
        command = GetConversationCommand(conversation_id=conversation_id)
        conversation = await service.get_conversation(command)
        if conversation is None:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return conversation
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Unhandled error in /conversations/%s: %s", conversation_id, exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")