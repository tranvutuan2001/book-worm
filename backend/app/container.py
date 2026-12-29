"""
Dependency-injection container (dependency_injector).

All application-wide singletons are declared here.  The container is
instantiated once in ``main.py`` and wired to the API route modules so that
FastAPI can resolve ``Depends(Provide[Container.<provider>])`` at startup.

Dependency graph
----------------
LLMService (Remote)
  ├─ DocumentAnalysisService
  │    └─ DocumentService
  ├─ ChatService
  └─ PDFSummarizationService

ConversationStore (File)
  └─ ConversationService
"""

from dependency_injector import containers, providers

from app.config.app_setting import app_setting
from app.infrastructure.conversation_store.file_conversation_store import FileConversationStore
from app.infrastructure.llm_connector.llm_service import LLMService
from app.services.chat_service import ChatService
from app.services.conversation_service import ConversationService
from app.services.document_analysis_service import DocumentAnalysisService
from app.services.document_service import DocumentService
from app.services.pdf_summarization_service import PDFSummarizationService


class Container(containers.DeclarativeContainer):
    llm_service = providers.Singleton(
        LLMService,
        base_url=app_setting.llm_server_url,
    )

    conversation_store = providers.Singleton(
        FileConversationStore,
        storage_path=app_setting.conversation_storage_path,
    )

    conversation_service = providers.Singleton(
        ConversationService,
        conversation_store=conversation_store,
    )

    document_analysis_service = providers.Singleton(
        DocumentAnalysisService,
        llm_service=llm_service,
    )

    document_service = providers.Singleton(
        DocumentService,
        analysis_service=document_analysis_service,
    )

    chat_service = providers.Singleton(
        ChatService,
        llm_service=llm_service,
        conversation_service=conversation_service,
    )

    pdf_summarization_service = providers.Singleton(
        PDFSummarizationService,
        llm_service=llm_service,
    )


# Module-level container instance — use this everywhere outside of FastAPI routes.
container = Container()
