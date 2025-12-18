"""Pydantic schemas for case-related API endpoints."""
from datetime import datetime
from uuid import UUID
from typing import Optional

from pydantic import BaseModel, Field


class CaseCreate(BaseModel):
    """Schema for creating a new case."""
    name: str = Field(..., min_length=1, max_length=255, description="Case name")
    description: Optional[str] = Field(None, description="Case description")


class CaseUpdate(BaseModel):
    """Schema for updating a case."""
    name: Optional[str] = Field(None, min_length=1, max_length=255, description="Case name")
    description: Optional[str] = Field(None, description="Case description")


class CaseResponse(BaseModel):
    """Response schema for a case."""
    id: UUID
    name: str
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    document_count: int = 0

    class Config:
        from_attributes = True


class CaseListResponse(BaseModel):
    """Response schema for a list of cases."""
    cases: list[CaseResponse]
    total: int
