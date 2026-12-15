"""
Chat service — orchestrates the document Q&A use case.

Receives a ``Conversation`` domain object, retrieves relevant context from the
document store via LLM tools, and returns an answer with citations.

This module has NO dependency on FastAPI; exceptions raised here are translated
to HTTP responses by the API route layer.
"""

import logging
import time
from typing import AsyncGenerator

from langfuse import observe
from app.util.exceptions import DocumentNotFoundError, LLMError
from app.config.app_setting import app_setting
from app.domain.entity.agent import Agent
from app.domain.entity.message import Message
from app.domain.enum.role import Role
from app.domain.value_object.chat_model_setting import ChatModelSettings
from app.domain.value_object.citation import Citation
from app.infrastructure.llm_connector import LLMService
from app.infrastructure.logging_config import (
    end_request_logging,
    get_request_logger,
    start_request_logging,
)
from app.domain.enum.tool_type import ToolType
from app.services.tools.tool_factory import ToolFactory
from app.services.tools.document_retrieval_tool import get_the_most_relevant_chunks
from app.services.commands.ask_question_command import AskQuestionCommand

logger = logging.getLogger("app.service")

_CHAT_TOOL_TYPES = (
    ToolType.DOCUMENT_SEARCH,
    ToolType.DOCUMENT_SUMMARY,
    ToolType.DOCUMENT_TITLE,
)

VERIFICATION_SYSTEM_PROMPT: str = (
    "You are a strict verification assistant.\n"
    "Your task is to check whether the provided answer correctly addresses "
    "the given task.\n"
    "CRITICAL RULES:\n"
    "  - Use only information verifiable with the provided tools.\n"
    "  - Remove any claims that cannot be verified.\n"
    "  - Do NOT add information from your own knowledge.\n"
    "  - Do NOT make assumptions beyond what tools confirm.\n"
    "  - If uncertain, remove the questionable content rather than keeping it.\n"
    "Return only the fact-checked final answer with no meta-commentary."
)

DOCUMENT_ASSISTANT_SYSTEM_PROMPT: str = (
    "You are a knowledgeable assistant in a document-analyzing system.\n"
    "Answer in the language of the question.\n"
    "Use the tools to retrieve the information needed to answer.\n"
    "All answers must be grounded in knowledge retrieved from the tools.\n"
    "Do not fabricate answers that are not supported by the tools.\n"
    "At the end of your response, briefly cite which part of the document "
    "informed your answer.\n"
    "Format your answer for human readability.\n"
    'If the answer cannot be found even after using the tools, respond with:\n'
    '"The provided data is not sufficient to answer this question."'
)

class ChatService:
    """Handles the document Q&A use case."""

    def __init__(self, llm_service: LLMService) -> None:
        self._llm = llm_service

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @observe()
    async def ask(self, command: AskQuestionCommand) -> tuple[str, list[Citation]]:
        """Answer the user's latest question about a document.

        Args:
            command: AskQuestionCommand containing messages and document info.

        Returns:
            Tuple of (verified answer string, list of citations).

        Raises:
            DocumentNotFoundError: If the document folder does not exist.
            LLMError: If the LLM call fails.
        """
        user_query = (
            command.messages[-1].content
            if command.messages
            else "No query"
        )

        start_request_logging(endpoint="/ask", user_query=user_query)
        req_logger = get_request_logger("app.api")

        req_logger.info(
            "Processing %d messages for document: %s",
            len(command.messages),
            command.document_name,
        )

        try:
            self._validate_document(command.document_name)

            tools = [
                ToolFactory.create(t, command.document_name)
                for t in _CHAT_TOOL_TYPES
            ]
            answer = await self._generate_answer(command.messages, tools)
            verified = await self._verify_answer(
                command.messages,
                answer,
                tools,
            )

            # Extract citations from the verified answer
            user_query = command.messages[-1].content if command.messages else "No query"
            citations = await self._extract_citations(verified, tools, command.document_name, user_query)

            end_request_logging(response_summary=verified, success=True)
            return verified, citations

        except (DocumentNotFoundError, LLMError):
            raise
        except Exception as exc:
            end_request_logging(response_summary=str(exc), success=False)
            logger.error("Unexpected error in ask(): %s", exc, exc_info=True)
            raise LLMError(f"Unexpected error during chat: {exc}") from exc

    # ------------------------------------------------------------------
    # Streaming API
    # ------------------------------------------------------------------

    async def stream_chat(self, command: AskQuestionCommand) -> AsyncGenerator[dict[str, object], None]:
        """Answer the user's latest question about a document with streaming.

        Args:
            command: AskQuestionCommand containing messages and document info.

        Yields:
            Dictionaries representing SSE events (thought, message, done, error).

        Raises:
            DocumentNotFoundError: If the document folder does not exist.
            LLMError: If the LLM call fails.
        """
        user_query = (
            command.messages[-1].content
            if command.messages
            else "No query"
        )

        # Validate document before starting
        self._validate_document(command.document_name)

        tools = [
            ToolFactory.create(t, command.document_name)
            for t in _CHAT_TOOL_TYPES
        ]

        # Pre-retrieve relevant context before streaming so the model has document knowledge
        req_logger = get_request_logger("app.api")
        try:
            req_logger.info("Pre-retrieving document context for query…")
            relevant_chunks = await get_the_most_relevant_chunks(
                None,  # RunContext is not needed for direct retrieval
                user_query,
                command.document_name,
            )

            # Build context from retrieved chunks
            context_parts = []
            for chunk in relevant_chunks:
                text = chunk.get('text', '')
                page = chunk.get('page', 1)
                if text:
                    context_parts.append(f"[Page {page}]: {text}")

            document_context = "\n\n".join(context_parts) if context_parts else ""
            req_logger.info("Retrieved %d relevant chunks (%d chars)", len(relevant_chunks), len(document_context))
        except Exception as exc:
            req_logger.warning("Failed to pre-retrieve document context: %s", exc)
            document_context = ""

        # Build enhanced messages with document context embedded as the first system message
        # This ensures the model has access to the document content from the start
        if document_context:
            enhanced_messages = []

            # First, add a system message with the retrieved context
            context_message = Message(
                id="document_context",
                role=Role.SYSTEM,
                content=f"BEFORE ACCESSING THE DOCUMENT, you have to first read carefully long document text below. The current question is: '{user_query}'. You need to think hard for 2-3 minutes and give a complete accurate answer directly based on the above document text.",
                timestamp=int(time.time() * 1000),
            )
            enhanced_messages.append(context_message)

            # Then add the original conversation messages (excluding the last user query)
            for msg in command.messages[:-1]:
                enhanced_messages.append(msg)

            # Finally, add the current user query as the last message
            enhanced_messages.append(command.messages[-1] if command.messages else Message(
                id="current_query",
                role=Role.USER,
                content=user_query,
                timestamp=int(time.time() * 1000),
            ))
        else:
            # If no context available, use original messages
            enhanced_messages = command.messages

        # Stream the answer generation
        agent = Agent(
            system_prompt=DOCUMENT_ASSISTANT_SYSTEM_PROMPT,
            tools=tools,
            model_settings=ChatModelSettings(thinking_level=command.thinking_level),
        )

        # Accumulate the streamed text and reasoning for the final event
        accumulated_text = ""
        accumulated_thought = ""

        # Track whether a terminal event has been emitted. The SSE contract is that
        # the stream is terminal after either ``done`` or ``error``; once one has been
        # emitted, no further event (especially an ``error``) may be sent.
        terminal_event_emitted = False

        try:
            # Call the LLM streaming method with enhanced messages that include document context
            async for chunk in self._llm.stream_chat(
                message_list=enhanced_messages,
                domain_agent=agent,
            ):
                # The LLM service yields chunks in OpenAI format with choices and delta.
                # oMLX puts the model's reasoning in a dedicated ``reasoning_content``
                # field on each delta, separate from the answer in ``content``; the two
                # phases never overlap in the observed chunks.
                if isinstance(chunk, dict) and "choices" in chunk:
                    delta = chunk["choices"][0].get("delta", {})
                    # Reasoning tokens arrive in their own field; surface them as
                    # thought events so the frontend can show the thinking separately
                    # from the answer, and accumulate for the done event.
                    if delta.get("reasoning_content"):
                        thought = delta["reasoning_content"]
                        accumulated_thought += thought
                        yield {"type": "thought", "data": {"delta": thought}}
                    if "content" in delta:
                        text = delta["content"]
                        accumulated_text += text
                        yield {"type": "message", "data": {"delta": text}}

            # After streaming is complete, run verification silently
            # Use the existing _verify_answer method
            verified = await self._verify_answer(
                command.messages,
                accumulated_text,
                tools,
            )

            # Extract citations from the verified answer
            citations = await self._extract_citations(verified, tools, command.document_name, user_query)

            # Emit the done event with the final result. This is the last event the
            # stream emits, so mark the stream terminal before yielding it.
            terminal_event_emitted = True
            yield {
                "type": "done",
                "data": {
                    "message": verified,
                    # Reasoning and answer are stored as separate fields so the
                    # frontend can render them separately, both live and in history.
                    "reasoning": accumulated_thought,
                    "conversation_id": command.conversation_id,
                    "timestamp": command.timestamp,
                    # Convert citation models to plain dicts so the event payload can be
                    # serialized with json.dumps by the route handler.
                    "citations": [c.model_dump() for c in citations],
                }
            }

        except Exception as exc:
            logger.error("Unexpected error in stream_chat(): %s", exc, exc_info=True)
            # Only emit an error event if no terminal event has been emitted yet.
            # This guarantees the stream stays terminal after ``done`` and never
            # appends an ``error`` event after it.
            if not terminal_event_emitted:
                yield {"type": "error", "data": {"message": "Failed to generate answer. Please try again."}}

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _validate_document(self, document_name: str | None) -> None:
        if not document_name:
            raise DocumentNotFoundError("Document name is required")
        doc_path = app_setting.data_storage_path / document_name
        if not doc_path.exists():
            raise DocumentNotFoundError(
                f"Document '{document_name}' not found at {doc_path}"
            )

    async def _generate_answer(
        self,
        message_list: list[Message],
        tools: list,
    ) -> str:
        try:
            agent = Agent(
                system_prompt=DOCUMENT_ASSISTANT_SYSTEM_PROMPT,
                tools=tools,
            )
            return await self._llm.agent_complete_chat(
                message_list=message_list,
                domain_agent=agent,
            )
        except Exception as exc:
            logger.error("LLM call failed: %s", exc, exc_info=True)
            raise LLMError(f"Failed to generate answer: {exc}") from exc

    async def _verify_answer(
        self,
        message_list: list[Message],
        answer: str,
        tools: list,
    ) -> str:
        req_logger = get_request_logger("app.api")

        context = (
            "\n".join(f"{m.role.value}: {m.content}" for m in message_list)
            if message_list
            else "N/A"
        )
        current_query = message_list[-1].content if message_list else "N/A"

        verification_prompt = (
            f"Conversation Context:\n{context}\n\n"
            f"Current User Query: {current_query}\n\n"
            f"Answer to Review:\n{answer}\n\n"
            "Verify every factual claim using tools. Return the verified final answer."
        )

        verification_message = [
            Message(
                id="verification",
                role=Role.USER,
                content=verification_prompt,
                timestamp=int(time.time() * 1000),
            )
        ]

        req_logger.info("Starting verification step…")
        try:
            verify_agent = Agent(
                system_prompt=VERIFICATION_SYSTEM_PROMPT,
                tools=tools,
            )
            verified = await self._llm.agent_complete_chat(
                message_list=verification_message,
                domain_agent=verify_agent,
            )
            req_logger.info("Verification complete (%d chars)", len(verified))
            return verified
        except Exception as exc:
            logger.error("Verification LLM call failed: %s", exc, exc_info=True)
            raise LLMError(f"Answer verification failed: {exc}") from exc

    async def _extract_citations(self, answer: str, tools: list, document_name: str, question: str) -> list[Citation]:
        """Extract citations from the document retrieval tool.

        Args:
            answer: The verified answer text.
            tools: The tools that were used.
            document_name: The name of the document being queried.
            question: The question asked by the user.

        Returns:
            List of citations extracted from the document.
        """
        citations: list[Citation] = []

        try:
            # Retrieve the most relevant chunks for this question
            # Pass None as the context since it's unused in the retrieval function
            chunks = await get_the_most_relevant_chunks(None, question, document_name)

            # Create citations from the retrieved chunks
            for chunk in chunks:
                chunk_text = chunk.get('text', '')
                page_num = chunk.get('page', 1)

                if chunk_text and len(chunk_text.strip()) > 0:
                    citations.append(Citation(
                        page=page_num,
                        text=chunk_text[:500]  # Limit citation text length
                    ))

        except Exception as exc:
            logger.warning("Failed to extract citations: %s", exc, exc_info=True)

        return citations