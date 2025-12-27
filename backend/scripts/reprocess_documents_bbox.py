"""
Script to reprocess existing documents to extract bounding box data.

This script:
1. Finds all documents without bbox data
2. Re-extracts paragraphs with bbox coordinates from the PDF files
3. Updates the database with the bbox data

Usage:
    python scripts/reprocess_documents_bbox.py
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from app.db.session import SessionLocal
from app.db.models import Document, Paragraph
from app.services.chunking import get_chunking_service
from app.core.config import get_settings
from sqlalchemy import select
from uuid import UUID
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()


def reprocess_document_bboxes(document_id: UUID, db: SessionLocal) -> bool:
    """
    Reprocess a single document to extract bbox data.

    Args:
        document_id: UUID of document to reprocess
        db: Database session

    Returns:
        True if successful, False otherwise
    """
    try:
        # Get document
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            logger.error(f"Document {document_id} not found")
            return False

        logger.info(f"Processing document: {doc.original_filename}")

        # Get PDF path
        if doc.pdf_path:
            pdf_path = settings.documents_dir / doc.pdf_path
        elif doc.file_path:
            pdf_path = settings.documents_dir / doc.file_path
        else:
            logger.error(f"No PDF path for document {document_id}")
            return False

        if not pdf_path.exists():
            logger.error(f"PDF file not found: {pdf_path}")
            return False

        # Extract paragraphs with bbox data
        chunking_service = get_chunking_service()
        paragraphs_with_bbox = chunking_service.extract_paragraphs(str(pdf_path))

        if not paragraphs_with_bbox:
            logger.warning(f"No paragraphs extracted from {doc.original_filename}")
            return False

        logger.info(f"Extracted {len(paragraphs_with_bbox)} paragraphs with bbox data")

        # Update existing paragraphs with bbox data
        existing_paragraphs = db.query(Paragraph).filter(
            Paragraph.document_id == document_id
        ).order_by(Paragraph.paragraph_index).all()

        # Match by paragraph index
        updated_count = 0
        for para in existing_paragraphs:
            if para.paragraph_index < len(paragraphs_with_bbox):
                chunk = paragraphs_with_bbox[para.paragraph_index]

                # Update bbox fields
                para.bbox_x0 = chunk.get('bbox_x0')
                para.bbox_y0 = chunk.get('bbox_y0')
                para.bbox_x1 = chunk.get('bbox_x1')
                para.bbox_y1 = chunk.get('bbox_y1')
                para.page_width = chunk.get('page_width')
                para.page_height = chunk.get('page_height')
                para.page_number = chunk.get('page_number')

                updated_count += 1

        db.commit()
        logger.info(f"Updated {updated_count} paragraphs with bbox data")
        return True

    except Exception as e:
        logger.error(f"Error reprocessing document {document_id}: {e}")
        db.rollback()
        return False


def main():
    """Main function to reprocess all documents without bbox data."""
    db = SessionLocal()

    try:
        # Find documents with paragraphs missing bbox data
        stmt = select(Document.id, Document.original_filename).join(
            Paragraph
        ).where(
            Paragraph.bbox_x0.is_(None)
        ).distinct()

        results = db.execute(stmt).all()

        if not results:
            logger.info("No documents found that need bbox reprocessing")
            return

        logger.info(f"Found {len(results)} documents to reprocess")

        success_count = 0
        fail_count = 0

        for doc_id, filename in results:
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing: {filename}")
            logger.info(f"{'='*60}")

            if reprocess_document_bboxes(doc_id, db):
                success_count += 1
            else:
                fail_count += 1

        logger.info(f"\n{'='*60}")
        logger.info(f"Reprocessing complete!")
        logger.info(f"Success: {success_count}")
        logger.info(f"Failed: {fail_count}")
        logger.info(f"{'='*60}")

    finally:
        db.close()


if __name__ == "__main__":
    main()
