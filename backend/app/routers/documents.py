"""Document management API endpoints."""
import logging
import os
from uuid import UUID
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.db.session import get_db
from app.db.models import Document, Case, ProcessingStatus, Paragraph
from app.schemas.documents import (
    DocumentResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentUploadResponse,
    ParagraphResponse,
    DocumentSummaryResponse,
    DocumentEntityResponse,
    ParagraphEntityResponse
)
from app.services.document_processor import process_document
from app.utils.file_storage import get_file_storage, FileStorageError
from app.services.text_extraction import get_supported_file_types

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/cases/{case_id}/documents/upload", response_model=list[DocumentUploadResponse], status_code=status.HTTP_201_CREATED)
async def upload_documents(
    case_id: UUID,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    files: list[UploadFile] = File(..., description="Document files to upload (supports multiple)")
):
    """
    Upload one or more documents to a case.

    The documents will be saved to storage and queued for processing in the background.
    Files are processed sequentially, not in parallel.

    Processing includes:
    - Text extraction
    - Structured metadata extraction
    - Named entity recognition (document and paragraph level)
    - Paragraph chunking
    - Embedding generation
    """
    # Verify case exists
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found"
        )

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No files provided"
        )

    results = []
    file_storage = get_file_storage()

    # Process each file sequentially
    for file in files:
        # Validate file type
        if not file.filename:
            results.append(DocumentUploadResponse(
                id=UUID("00000000-0000-0000-0000-000000000000"),
                original_filename="unknown",
                file_type="unknown",
                processing_status="ERROR",
                message="Filename is required"
            ))
            continue

        file_extension = file.filename.rsplit('.', 1)[-1].lower() if '.' in file.filename else ''
        if file_extension not in get_supported_file_types():
            results.append(DocumentUploadResponse(
                id=UUID("00000000-0000-0000-0000-000000000000"),
                original_filename=file.filename,
                file_type=file_extension,
                processing_status="ERROR",
                message=f"Unsupported file type. Supported: {', '.join(get_supported_file_types())}"
            ))
            continue

        try:
            # Save file to storage
            storage_path, file_hash = file_storage.save_uploaded_file(
                case_id=case_id,
                file_obj=file.file,
                filename=file.filename
            )

            # Check for duplicate file hash
            existing_doc = db.query(Document).filter(Document.hash == file_hash).first()
            if existing_doc:
                logger.info(f"Document with hash {file_hash} already exists: {existing_doc.id}")
                results.append(DocumentUploadResponse(
                    id=existing_doc.id,
                    original_filename=existing_doc.original_filename,
                    file_type=existing_doc.file_type,
                    processing_status=existing_doc.processing_status.value,
                    message="Document already exists (duplicate detected)"
                ))
                continue

            # Create document record
            document = Document(
                case_id=case_id,
                original_filename=file.filename,
                storage_path=storage_path,
                file_type=file_extension,
                hash=file_hash,
                processing_status=ProcessingStatus.PENDING
            )

            db.add(document)
            db.commit()
            db.refresh(document)

            logger.info(f"Created document {document.id} for case {case_id}: {file.filename}")

            # Queue background processing (creates its own DB session)
            background_tasks.add_task(process_document, document.id)
            logger.info(f"Queued background processing for document {document.id}")

            results.append(DocumentUploadResponse(
                id=document.id,
                original_filename=document.original_filename,
                file_type=document.file_type,
                processing_status=document.processing_status.value
            ))

        except FileStorageError as e:
            logger.error(f"File storage error for {file.filename}: {e}")
            results.append(DocumentUploadResponse(
                id=UUID("00000000-0000-0000-0000-000000000000"),
                original_filename=file.filename,
                file_type=file_extension,
                processing_status="ERROR",
                message=f"Failed to save file: {str(e)}"
            ))
        except Exception as e:
            logger.error(f"Unexpected error uploading {file.filename}: {e}", exc_info=True)
            results.append(DocumentUploadResponse(
                id=UUID("00000000-0000-0000-0000-000000000000"),
                original_filename=file.filename,
                file_type=file_extension,
                processing_status="ERROR",
                message=f"Upload failed: {str(e)}"
            ))

    return results


@router.get("/cases/{case_id}/documents", response_model=DocumentListResponse)
def list_case_documents(
    case_id: UUID,
    db: Session = Depends(get_db)
):
    """List all documents in a case."""
    # Verify case exists
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found"
        )

    # Get documents with summaries and entities (eager loading)
    documents = (
        db.query(Document)
        .filter(Document.case_id == case_id)
        .options(
            joinedload(Document.summary),
            joinedload(Document.entities)
        )
        .all()
    )

    # Convert to response schema
    doc_responses = []
    for doc in documents:
        doc_response = DocumentResponse.model_validate(doc)
        if doc.summary:
            doc_response.summary = DocumentSummaryResponse.model_validate(doc.summary)
        if doc.entities:
            doc_response.entities = [
                DocumentEntityResponse.model_validate(e) for e in doc.entities
            ]
        doc_responses.append(doc_response)

    return DocumentListResponse(
        documents=doc_responses,
        total=len(doc_responses)
    )


@router.get("/documents/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: UUID,
    include_paragraphs: bool = True,
    db: Session = Depends(get_db)
):
    """
    Get document details including summary, entities, and optionally paragraphs.

    Args:
        document_id: Document UUID
        include_paragraphs: Whether to include paragraphs in response (default: True)
    """
    # Build query with eager loading
    query = db.query(Document).filter(Document.id == document_id).options(
        joinedload(Document.summary),
        joinedload(Document.entities)
    )

    if include_paragraphs:
        # Eagerly load paragraphs and their entities
        query = query.options(
            joinedload(Document.paragraphs).joinedload(Paragraph.entities)
        )

    document = query.first()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found"
        )

    # Build response
    response = DocumentDetailResponse.model_validate(document)

    if document.summary:
        response.summary = DocumentSummaryResponse.model_validate(document.summary)

    if document.entities:
        response.entities = [
            DocumentEntityResponse.model_validate(e) for e in document.entities
        ]

    if include_paragraphs and document.paragraphs:
        response.paragraphs = [
            ParagraphResponse.model_validate(p)
            for p in sorted(document.paragraphs, key=lambda x: x.paragraph_index)
        ]

    return response


@router.get("/documents/{document_id}/pdf")
def get_document_pdf(
    document_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Serve PDF file for viewing.

    Returns the PDF file for browser viewing or download.
    All documents are stored as PDFs after processing.
    """
    # Get document from database
    document = db.query(Document).filter(Document.id == document_id).first()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found"
        )

    # Only serve PDF files
    if document.file_type != 'pdf':
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Document is not a PDF (type: {document.file_type})"
        )

    # Build full file path
    file_storage = get_file_storage()
    pdf_path = file_storage.get_absolute_path(document.storage_path)

    if not os.path.exists(str(pdf_path)):
        logger.error(f"PDF file not found on disk: {pdf_path}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="PDF file not found on server"
        )

    # Return PDF file for inline viewing
    return FileResponse(
        path=str(pdf_path),
        media_type='application/pdf',
        headers={
            'Content-Disposition': 'inline',
            'Accept-Ranges': 'bytes',
            'Cache-Control': 'no-cache'
        }
    )


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: UUID,
    db: Session = Depends(get_db)
):
    """Delete a document and its associated data."""
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document {document_id} not found"
        )

    try:
        # Delete file from storage
        file_storage = get_file_storage()
        file_storage.delete_file(document.storage_path)

        # Delete from database (cascades to summary, paragraphs, citations)
        db.delete(document)
        db.commit()

        logger.info(f"Deleted document {document_id}: {document.original_filename}")

    except Exception as e:
        logger.error(f"Error deleting document {document_id}: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {str(e)}"
        )
