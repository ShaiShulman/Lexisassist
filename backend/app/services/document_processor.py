"""Document processing orchestration service."""
import logging
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models import Document, DocumentSummary, Paragraph, ProcessingStatus
from app.services.text_extraction import extract_text, TextExtractionError
from app.services.chunking import split_into_paragraphs
from app.services.embeddings import get_embeddings_service, EmbeddingGenerationError
from app.services.summarization import get_summarization_service
from app.utils.file_storage import get_file_storage

logger = logging.getLogger(__name__)


class DocumentProcessingError(Exception):
    """Exception raised when document processing fails."""
    pass


class DocumentProcessor:
    """Service for processing uploaded documents."""

    def __init__(self):
        """Initialize document processor with required services."""
        self.embeddings_service = get_embeddings_service()
        self.summarization_service = get_summarization_service()
        self.file_storage = get_file_storage()

    def process_document(self, document_id: UUID, db: Session):
        """
        Process a document: extract text, generate summary, create embeddings.

        Args:
            document_id: Document UUID to process
            db: Database session

        Raises:
            DocumentProcessingError: If processing fails
        """
        # Get document from database
        document = db.query(Document).filter(Document.id == document_id).first()
        if not document:
            raise DocumentProcessingError(f"Document {document_id} not found")

        logger.info(f"Processing document {document_id}: {document.original_filename}")

        try:
            # Update status to PROCESSING
            document.processing_status = ProcessingStatus.PROCESSING
            document.error_message = None
            db.commit()

            # Step 1: Extract text from file
            logger.info(f"Step 1: Extracting text from {document.original_filename}")
            absolute_path = self.file_storage.get_absolute_path(document.storage_path)
            text = extract_text(str(absolute_path), document.file_type)

            if not text or not text.strip():
                raise TextExtractionError("No text extracted from document")

            logger.info(f"Extracted {len(text)} characters")

            # Step 2: Generate summary
            logger.info(f"Step 2: Generating summary for {document.original_filename}")
            summary_text = self.summarization_service.generate_summary(
                text=text,
                filename=document.original_filename
            )
            logger.info(f"Generated summary: {len(summary_text)} characters")

            # Step 3: Embed summary
            logger.info(f"Step 3: Embedding summary")
            summary_embedding = self.embeddings_service.embed_text(summary_text)

            # Save summary to database
            summary = DocumentSummary(
                document_id=document.id,
                summary_text=summary_text,
                embedding=summary_embedding,
                model=self.summarization_service.model
            )
            db.add(summary)
            db.commit()
            logger.info(f"Saved summary for document {document_id}")

            # Step 4: Split into paragraphs
            logger.info(f"Step 4: Splitting text into paragraphs")
            chunks = split_into_paragraphs(text)
            logger.info(f"Created {len(chunks)} paragraph chunks")

            # Step 5: Embed paragraphs in batches
            logger.info(f"Step 5: Embedding {len(chunks)} paragraphs")
            chunk_texts = [chunk.text for chunk in chunks]
            embeddings = self.embeddings_service.embed_batch(chunk_texts)

            # Step 6: Save paragraphs to database
            logger.info(f"Step 6: Saving {len(chunks)} paragraphs to database")
            paragraphs = []
            for chunk, embedding in zip(chunks, embeddings):
                paragraph = Paragraph(
                    document_id=document.id,
                    paragraph_index=chunk.index,
                    text=chunk.text,
                    page_number=chunk.page_number,
                    embedding=embedding
                )
                paragraphs.append(paragraph)

            db.add_all(paragraphs)
            db.commit()
            logger.info(f"Saved {len(paragraphs)} paragraphs for document {document_id}")

            # Update status to COMPLETED
            document.processing_status = ProcessingStatus.COMPLETED
            db.commit()

            logger.info(f"Successfully processed document {document_id}: {document.original_filename}")

        except TextExtractionError as e:
            error_msg = f"Text extraction failed: {str(e)}"
            logger.error(error_msg)
            document.processing_status = ProcessingStatus.ERROR
            document.error_message = error_msg
            db.commit()
            raise DocumentProcessingError(error_msg)

        except EmbeddingGenerationError as e:
            error_msg = f"Embedding generation failed: {str(e)}. This is usually an OpenAI API issue."
            logger.error(f"Embedding error for document {document_id}: {e}", exc_info=True)
            document.processing_status = ProcessingStatus.ERROR
            document.error_message = error_msg
            db.commit()
            raise DocumentProcessingError(error_msg)

        except Exception as e:
            error_msg = f"Processing failed: {str(e)}"
            logger.error(f"Error processing document {document_id}: {e}", exc_info=True)
            document.processing_status = ProcessingStatus.ERROR
            document.error_message = error_msg
            db.commit()
            raise DocumentProcessingError(error_msg)


# Singleton instance
_document_processor = None


def get_document_processor() -> DocumentProcessor:
    """Get singleton document processor instance."""
    global _document_processor
    if _document_processor is None:
        _document_processor = DocumentProcessor()
    return _document_processor


def process_document(document_id: UUID):
    """Convenience function to process a document with its own database session."""
    from app.db.session import SessionLocal

    logger.info(f"Starting document processing for document {document_id}")

    db = SessionLocal()
    try:
        processor = get_document_processor()
        processor.process_document(document_id, db)
        logger.info(f"Completed processing for document {document_id}")
    except Exception as e:
        logger.error(
            f"Background task failed for document {document_id}: {e}",
            exc_info=True
        )
        # Re-raise to ensure error is visible
        raise
    finally:
        db.close()
        logger.info(f"Closed database session for document {document_id}")
