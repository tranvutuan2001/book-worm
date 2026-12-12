"""Document management routes (upload, listing, and PDF summarization)."""

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from dependency_injector.wiring import Provide, inject

from app.api.dto.document_info import DocumentInfo
from app.api.dto.document_status import DocumentStatus
from app.api.dto.documents_response import DocumentsResponse
from app.api.dto.upload_response import UploadResponse
from app.api.dto.summarize_response import SummarizeResponse
from app.api.mapper.document_mapper import DocumentMapper
from app.container import Container
from app.util.exceptions import DocumentNotFoundError, DocumentProcessingError, InvalidDocumentError
from app.services.document_service import DocumentService
from app.services.pdf_summarization_service import PDFSummarizationService
from app.services.commands.list_documents_command import ListDocumentsCommand

logger = logging.getLogger("app.api")

router = APIRouter(tags=["Documents"])


@router.post(
    "/upload",
    response_model=UploadResponse,
    summary="Upload a PDF document",
    description=(
        "Upload a PDF file for analysis.  The document is saved to disk and "
        "pre-analysis (chunking, summaries, embeddings) runs in the background.  "
        "Poll ``GET /documents`` to check when status changes to ``ready``."
    ),
)
@inject
async def upload_document(
    file: UploadFile = File(description="PDF file to upload"),
    service: DocumentService = Depends(Provide[Container.document_service]),
) -> UploadResponse:
    logger.info("POST /upload — file: %s", file.filename)
    try:
        command = await DocumentMapper.map_to_upload_command(file)
        result = await service.upload_document(command)
        return UploadResponse(
            message="Document uploaded successfully and analysis started",
            document_name=result.document_name,
            status=DocumentStatus(result.status.value),
        )
    except InvalidDocumentError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except DocumentProcessingError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Unhandled error in /upload: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error")


@router.post(
    "/documents/{document_name}/summarize",
    response_model=SummarizeResponse,
    summary="Summarize a document as a PDF JSON",
    description=(
        "Three-step pipeline: "
        "(1) generate a rich text summary via LLM + document retrieval tools; "
        "(2) convert the text into a structured JSON array conforming to pdf-schema.json "
        "using outlines constrained generation; "
        "(3) validate the JSON against the schema.  "
        "The result is stored under ``pdf/`` and also returned in the response body."
    ),
)
@inject
async def summarize_document(
    document_name: str,
    service: PDFSummarizationService = Depends(Provide[Container.pdf_summarization_service]),
) -> SummarizeResponse:
    logger.info("POST /documents/%s/summarize", document_name)
    try:
        command = DocumentMapper.map_to_summarize_command(document_name)
        result = await service.summarize(command)
        return SummarizeResponse(
            document_name=document_name,
            output_file=result["output_file"],
            content=result["content"],
        )
    except DocumentNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except DocumentProcessingError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Unhandled error in /summarize: %s", exc, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get(
    "/documents",
    response_model=DocumentsResponse,
    summary="List uploaded documents",
    description=(
        "Return all documents currently stored on the server along with their "
        "processing status (``processing``, ``analyzing``, or ``ready``)."
    ),
)
@inject
async def list_documents(
    service: DocumentService = Depends(Provide[Container.document_service]),
) -> DocumentsResponse:
    logger.info("GET /documents")
    try:
        command = ListDocumentsCommand()
        result = await service.list_documents(command)
        return DocumentsResponse(
            documents=[
                DocumentInfo(
                    name=doc.name,
                    status=DocumentStatus(doc.status.value),
                    path=doc.path,
                )
                for doc in result.documents
            ]
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Unhandled error in /documents: %s", exc, exc_info=True
        )
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get(
    "/documents/{document_name}/file",
    summary="Get the original PDF file",
    description=(
        "Return the original PDF file for an uploaded document."
    ),
)
async def get_document_file(document_name: str):
    logger.info("GET /documents/%s/file", document_name)
    try:
        from app.config.app_setting import app_setting

        # Validate document name ( prevent path traversal, etc.)
        safe_name = Path(document_name).stem.lower()
        safe_chars = set("abcdefghijklmnopqrstuvwxyz0123456789_-")
        if not safe_name or not set(safe_name).issubset(safe_chars):
            raise HTTPException(status_code=400, detail="Invalid document name")

        # Check if file exists in the data storage directory structure
        # Documents are stored as: data_storage_path/document_name/document_name.pdf
        pdf_path = app_setting.data_storage_path / safe_name / f"{safe_name}.pdf"
        if not pdf_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Document '{safe_name}' not found",
            )

        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename=f"{safe_name}.pdf",
            content_disposition_type="inline",
        )

    except HTTPException:
        raise
    except Exception as exc:
        logger.error(
            "Unhandled error in /documents/%s/file: %s",
            document_name,
            exc,
            exc_info=True,
        )
        raise HTTPException(status_code=500, detail="Internal server error")
