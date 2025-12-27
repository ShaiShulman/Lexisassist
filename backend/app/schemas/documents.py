"""Pydantic schemas for document-related API endpoints."""
from datetime import datetime, date
from uuid import UUID
from typing import Optional

from pydantic import BaseModel, Field


class DocumentEntityResponse(BaseModel):
    """Response schema for a document entity."""
    id: UUID
    document_id: UUID
    entity_text: str
    entity_type: str  # PERSON or ORG
    frequency: int

    class Config:
        from_attributes = True


class ParagraphEntityResponse(BaseModel):
    """Response schema for a paragraph entity."""
    id: UUID
    paragraph_id: UUID
    entity_text: str
    entity_type: str  # PERSON or ORG
    frequency: int

    class Config:
        from_attributes = True


class ParagraphResponse(BaseModel):
    """Response schema for a document paragraph."""
    id: UUID
    document_id: UUID
    paragraph_index: int
    text: str
    page_number: Optional[int] = None

    # Bounding box coordinates in PDF points (72 DPI)
    bbox_x0: Optional[float] = None
    bbox_y0: Optional[float] = None
    bbox_x1: Optional[float] = None
    bbox_y1: Optional[float] = None
    page_width: Optional[float] = None
    page_height: Optional[float] = None

    entities: list[ParagraphEntityResponse] = []

    class Config:
        from_attributes = True


class DocumentSummaryResponse(BaseModel):
    """Response schema for a document summary with structured metadata."""
    id: UUID
    document_id: UUID
    document_date: Optional[date] = None
    title: str
    description: str
    summary: str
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
    processing_step: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    summary: Optional[DocumentSummaryResponse] = None
    entities: list[DocumentEntityResponse] = []

    class Config:
        from_attributes = True


class DocumentDetailResponse(BaseModel):
    """Detailed response schema for a document including paragraphs."""
    id: UUID
    case_id: UUID
    original_filename: str
    file_type: str
    processing_status: str
    processing_step: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    summary: Optional[DocumentSummaryResponse] = None
    entities: list[DocumentEntityResponse] = []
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
    processing_step: Optional[str] = None
    message: str = "Document uploaded successfully and queued for processing"

    class Config:
        from_attributes = True
