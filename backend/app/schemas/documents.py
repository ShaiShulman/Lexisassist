"""Pydantic schemas for document-related API endpoints."""
from datetime import datetime
from uuid import UUID
from typing import Optional

from pydantic import BaseModel, Field


class ParagraphResponse(BaseModel):
    """Response schema for a document paragraph."""
    id: UUID
    document_id: UUID
    paragraph_index: int
    text: str
    page_number: Optional[int] = None

    class Config:
        from_attributes = True


class DocumentSummaryResponse(BaseModel):
    """Response schema for a document summary."""
    id: UUID
    document_id: UUID
    summary_text: str
    model: str
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    """Response schema for a document."""
    id: UUID
    case_id: UUID
    original_filename: str
    file_type: str
    processing_status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    summary: Optional[DocumentSummaryResponse] = None

    class Config:
        from_attributes = True


class DocumentDetailResponse(BaseModel):
    """Detailed response schema for a document including paragraphs."""
    id: UUID
    case_id: UUID
    original_filename: str
    file_type: str
    processing_status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    summary: Optional[DocumentSummaryResponse] = None
    paragraphs: list[ParagraphResponse] = []

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    """Response schema for a list of documents."""
    documents: list[DocumentResponse]
    total: int


class DocumentUploadResponse(BaseModel):
    """Response schema for document upload."""
    id: UUID
    original_filename: str
    file_type: str
    processing_status: str
    message: str = "Document uploaded successfully and queued for processing"

    class Config:
        from_attributes = True
