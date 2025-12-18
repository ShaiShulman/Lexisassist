"""Case management API endpoints."""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.db.session import get_db
from app.db.models import Case, Document
from app.schemas.cases import CaseCreate, CaseUpdate, CaseResponse, CaseListResponse
from app.utils.file_storage import get_file_storage

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_case(
    case_data: CaseCreate,
    db: Session = Depends(get_db)
):
    """Create a new litigation case."""
    try:
        case = Case(
            name=case_data.name,
            description=case_data.description
        )

        db.add(case)
        db.commit()
        db.refresh(case)

        logger.info(f"Created case {case.id}: {case.name}")

        response = CaseResponse.model_validate(case)
        response.document_count = 0
        return response

    except Exception as e:
        logger.error(f"Error creating case: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create case: {str(e)}"
        )


@router.get("/", response_model=CaseListResponse)
def list_cases(
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 100
):
    """List all cases with document counts."""
    try:
        # Get cases with document counts
        cases_with_counts = (
            db.query(Case, func.count(Document.id).label('document_count'))
            .outerjoin(Document, Case.id == Document.case_id)
            .group_by(Case.id)
            .order_by(Case.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

        # Convert to response schema
        case_responses = []
        for case, doc_count in cases_with_counts:
            case_response = CaseResponse.model_validate(case)
            case_response.document_count = doc_count
            case_responses.append(case_response)

        # Get total count
        total = db.query(func.count(Case.id)).scalar()

        return CaseListResponse(
            cases=case_responses,
            total=total
        )

    except Exception as e:
        logger.error(f"Error listing cases: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list cases: {str(e)}"
        )


@router.get("/{case_id}", response_model=CaseResponse)
def get_case(
    case_id: UUID,
    db: Session = Depends(get_db)
):
    """Get a specific case by ID."""
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found"
        )

    # Get document count
    doc_count = db.query(func.count(Document.id)).filter(Document.case_id == case_id).scalar()

    response = CaseResponse.model_validate(case)
    response.document_count = doc_count
    return response


@router.put("/{case_id}", response_model=CaseResponse)
def update_case(
    case_id: UUID,
    case_data: CaseUpdate,
    db: Session = Depends(get_db)
):
    """Update a case."""
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found"
        )

    try:
        # Update fields that are provided
        update_data = case_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(case, field, value)

        db.commit()
        db.refresh(case)

        logger.info(f"Updated case {case_id}: {case.name}")

        # Get document count
        doc_count = db.query(func.count(Document.id)).filter(Document.case_id == case_id).scalar()

        response = CaseResponse.model_validate(case)
        response.document_count = doc_count
        return response

    except Exception as e:
        logger.error(f"Error updating case {case_id}: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update case: {str(e)}"
        )


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(
    case_id: UUID,
    db: Session = Depends(get_db)
):
    """
    Delete a case and all associated documents.

    WARNING: This will permanently delete all documents, summaries, paragraphs,
    and queries associated with this case.
    """
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found"
        )

    try:
        # Delete all files for this case
        file_storage = get_file_storage()
        file_storage.delete_case_files(case_id)

        # Delete from database (cascades to documents, summaries, paragraphs, queries, citations)
        db.delete(case)
        db.commit()

        logger.info(f"Deleted case {case_id}: {case.name}")

    except Exception as e:
        logger.error(f"Error deleting case {case_id}: {e}", exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete case: {str(e)}"
        )
