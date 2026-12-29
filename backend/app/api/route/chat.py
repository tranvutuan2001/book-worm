"""Chat (document Q&A) route."""
import json
import logging


from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from dependency_injector.wiring import Provide, inject

from app.api.dto.ask_request import AskRequest
from app.api.dto.ask_response import AskResponse
from app.api.mapper.chat_mapper import ChatMapper
from app.container import Container
from app.util.exceptions import ConversationStorageError, DocumentNotFoundError, LLMError
from app.services.chat_service import ChatService

logger = logging.getLogger("app.api")

router = APIRouter(tags=["Document Analysis"])


@router.post(
    "/ask",
    response_model=AskResponse,
    summary="Ask a question about a document",
    description=(
        "Submit a conversation containing the user's question and receive an "
        "AI-generated answer grounded in the specified document's content.  "
        "``document_name`` in the request body must match an already-uploaded "
        "and fully analysed document."
    ),
)
@inject
async def ask(
    payload: AskRequest,
    service: ChatService = Depends(Provide[Container.chat_service]),
) -> AskResponse:
    logger.info("POST /ask — document: %s", payload.document_name)
    try:
        command = ChatMapper.map_to_ask_command(payload)
        answer, citations = await service.ask(command)
        return AskResponse(
            message=answer,
            conversation_id=payload.id,
            timestamp=payload.timestamp,
            citations=citations,
        )
    except DocumentNotFoundError:
        raise HTTPException(status_code=404, detail="Document not found")
    except LLMError:
        raise HTTPException(status_code=502, detail="Failed to generate answer. Please try again.")
    except ConversationStorageError:
        raise HTTPException(status_code=500, detail="Internal server error")
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Unhandled error in /ask: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post(
    "/ask/stream",
    summary="Ask a question about a document with streaming response",
    description=(
        "Submit a conversation containing the user's question and follow the "
        "answer being written and checked, as Server-Sent Events in this order:\n\n"
        "- ``thought`` (0 to many), ``{\"delta\": string}``: the next piece of "
        "reasoning or draft answer. Both are working text, not the answer.\n"
        "- ``verifying`` (0 or 1), ``{}``: the draft is finished and the check starts.\n"
        "- ``done``, ``{\"message\": string, \"reasoning\": string, "
        "\"conversation_id\": string, \"timestamp\": integer, \"citations\": "
        "[{\"page\": integer, \"text\": string}]}``: the checked answer.\n"
        "- ``error``, ``{\"message\": string}``: a sentence that is safe to show. "
        "It can replace anything that has not been sent yet.\n\n"
        "The stream ends with exactly one ``done`` or ``error``. Every failure after "
        "the request is accepted, including an unknown document, is an ``error`` event."
    ),
)
@inject
async def ask_stream(
    payload: AskRequest,
    service: ChatService = Depends(Provide[Container.chat_service]),
):
    """
    Stream an answer about the document on a question.

    Yields Server-Sent Events with this format:
    - event: thought
      data: {"delta": "..."}

    - event: verifying
      data: {}

    - event: done
      data: {"message": "...", "reasoning": "...", "conversation_id": "...", "timestamp": ..., "citations": [...]}

    - event: error
      data: {"message": "..."}
    """
    logger.info("POST /ask/stream — document: %s", payload.document_name)

    async def event_generator():
        # Track whether a terminal event has been emitted. The SSE contract is that
        # the stream is terminal after either ``done`` or ``error``; once one has been
        # sent, no further event (especially an ``error``) may be emitted.
        terminal_event_emitted = False

        try:
            command = ChatMapper.map_to_ask_command(payload)

            async for event in service.stream_chat(command):
                if isinstance(event, dict):
                    event_type = event.get("type", "")
                    data = event.get("data", {})

                    if event_type == "thought":
                        # Send a reasoning delta event — the model's thinking,
                        # separate from the answer
                        yield f"event: {event_type}\n"
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
                    elif event_type == "verifying":
                        # Tell the client that the draft is finished and its check starts
                        yield f"event: {event_type}\n"
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
                    elif event_type == "done":
                        # Send the done event and end the stream
                        terminal_event_emitted = True
                        yield f"event: done\n"
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
                        break
                    elif event_type == "error":
                        # Send an error event and stop
                        terminal_event_emitted = True
                        yield f"event: error\n"
                        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
                        break
                    else:
                        # Skip other events (unknown or no-content)
                        continue

        except ConversationStorageError:
            if not terminal_event_emitted:
                error_data = {"message": "Internal server error"}
                yield f"event: error\n"
                yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"
        except Exception as exc:
            logger.error("Unhandled error in /ask/stream: %s", exc, exc_info=True)
            # Only emit an error event if no terminal event has been emitted yet.
            # This guarantees the stream stays terminal after ``done`` and never
            # appends an ``error`` event after it.
            if not terminal_event_emitted:
                error_data = {"message": "An error occurred while processing your request."}
                yield f"event: error\n"
                yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable Nginx buffering
        },
    )
