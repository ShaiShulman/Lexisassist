"""Pydantic schemas for Q&A-related API endpoints."""
from datetime import datetime
from uuid import UUID
from typing import Optional

from pydantic import BaseModel, Field


class CitationResponse(BaseModel):
    """Response schema for a citation."""
    id: UUID
    document_id: UUID
    document_filename: str
    paragraph_id: UUID
    paragraph_index: int
    paragraph_text: str
    page_number: Optional[int] = None

    # Bounding box coordinates in PDF points (72 DPI)
    bbox_x0: Optional[float] = None
    bbox_y0: Optional[float] = None
    bbox_x1: Optional[float] = None
    bbox_y1: Optional[float] = None
    page_width: Optional[float] = None
    page_height: Optional[float] = None

    similarity_score: float
    citation_order: int

    class Config:
        from_attributes = True


class QuestionRequest(BaseModel):
    """Request schema for asking a question."""
    question: str = Field(..., min_length=1, description="Question to ask about the case documents")
    max_documents: int | None = Field(
        None,
        ge=1,
        le=1000,
        description="Maximum number of documents to search (defaults to config setting)"
    )


class AnswerResponse(BaseModel):
    """Response schema for an answer."""
    query_id: UUID
    question: str
    answer: str
    citations: list[CitationResponse]
    model: str
    tokens_used: int | None
    created_at: datetime

    class Config:
        from_attributes = True


class QueryHistoryResponse(BaseModel):
    """Response schema for query history."""
    queries: list[AnswerResponse]
    total: int
