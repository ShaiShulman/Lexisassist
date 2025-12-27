"""Q&A API endpoints."""
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.db.models import Case, Query, QueryCitation, Document, Paragraph
from app.schemas.qa import (
    QuestionRequest,
    AnswerResponse,
    CitationResponse,
    QueryHistoryResponse
)
from app.services.qa_pipeline import get_qa_pipeline

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/cases/{case_id}/qa", response_model=AnswerResponse, status_code=status.HTTP_200_OK)
async def ask_question(
    case_id: UUID,
    request: QuestionRequest,
    db: Session = Depends(get_db)
):
    """
    Ask a question about documents in a case.

    Uses hybrid RAG approach:
    1. Searches document summaries to find relevant documents
    2. Searches paragraphs within those documents
    3. Uses LLM to generate answer with citations
    """
    # Verify case exists
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found"
        )

    # Check if case has any documents
    doc_count = db.query(Document).filter(Document.case_id == case_id).count()
    if doc_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Case has no documents. Please upload documents before asking questions."
        )

    try:
        # Run Q&A pipeline
        qa_pipeline = get_qa_pipeline()
        result = qa_pipeline.answer_question(
            case_id=case_id,
            question=request.question,
            db=db,
            top_k_summaries=request.max_documents  # Pass from request (None = use default)
        )

        # Build response with citations
        citations = [
            CitationResponse(
                id=UUID(int=0),  # Placeholder, will be filled from DB
                document_id=cite.document_id,
                document_filename=cite.document_filename,
                paragraph_id=cite.paragraph_id,
                paragraph_index=cite.paragraph_index,
                paragraph_text=cite.paragraph_text,
                page_number=cite.page_number,
                bbox_x0=cite.bbox_x0,
                bbox_y0=cite.bbox_y0,
                bbox_x1=cite.bbox_x1,
                bbox_y1=cite.bbox_y1,
                page_width=cite.page_width,
                page_height=cite.page_height,
                similarity_score=cite.similarity_score,
                citation_order=i
            )
            for i, cite in enumerate(result.citations)
        ]

        # Get actual citation IDs from database
        query_citations = db.query(QueryCitation).filter(
            QueryCitation.query_id == result.query_id
        ).all()

        for qc in query_citations:
            for cite_resp in citations:
                if cite_resp.paragraph_id == qc.paragraph_id:
                    cite_resp.id = qc.id
                    break

        # Get query from DB to get created_at
        query = db.query(Query).filter(Query.id == result.query_id).first()

        return AnswerResponse(
            query_id=result.query_id,
            question=result.question,
            answer=result.answer,
            citations=citations,
            model=result.model,
            tokens_used=result.tokens_used,
            created_at=query.created_at
        )

    except Exception as e:
        logger.error(f"Error processing question for case {case_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process question: {str(e)}"
        )


@router.get("/cases/{case_id}/qa/history", response_model=QueryHistoryResponse)
def get_query_history(
    case_id: UUID,
    db: Session = Depends(get_db),
    limit: int = 50
):
    """
    Get Q&A history for a case.

    Returns the most recent queries with their answers and citations.
    """
    # Verify case exists
    case = db.query(Case).filter(Case.id == case_id).first()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case {case_id} not found"
        )

    try:
        # Get queries with citations
        queries = (
            db.query(Query)
            .filter(Query.case_id == case_id)
            .order_by(Query.created_at.desc())
            .limit(limit)
            .all()
        )

        # Build response
        query_responses = []
        for query in queries:
            # Get citations for this query
            query_citations = (
                db.query(QueryCitation, Document, Paragraph)
                .join(Document, QueryCitation.document_id == Document.id)
                .join(Paragraph, QueryCitation.paragraph_id == Paragraph.id)
                .filter(QueryCitation.query_id == query.id)
                .order_by(QueryCitation.citation_order)
                .all()
            )

            citations = [
                CitationResponse(
                    id=qc.id,
                    document_id=qc.document_id,
                    document_filename=doc.original_filename,
                    paragraph_id=qc.paragraph_id,
                    paragraph_index=para.paragraph_index,
                    paragraph_text=para.text,
                    page_number=para.page_number,
                    bbox_x0=para.bbox_x0,
                    bbox_y0=para.bbox_y0,
                    bbox_x1=para.bbox_x1,
                    bbox_y1=para.bbox_y1,
                    page_width=para.page_width,
                    page_height=para.page_height,
                    similarity_score=qc.similarity_score,
                    citation_order=qc.citation_order
                )
                for qc, doc, para in query_citations
            ]

            query_responses.append(
                AnswerResponse(
                    query_id=query.id,
                    question=query.question,
                    answer=query.answer,
                    citations=citations,
                    model=query.model,
                    tokens_used=query.tokens_used,
                    created_at=query.created_at
                )
            )

        return QueryHistoryResponse(
            queries=query_responses,
            total=len(query_responses)
        )

    except Exception as e:
        logger.error(f"Error fetching query history for case {case_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch query history: {str(e)}"
        )
