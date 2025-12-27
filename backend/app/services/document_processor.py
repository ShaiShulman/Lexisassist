"""Document processing orchestration service."""
import logging
import os
from uuid import UUID

from sqlalchemy.orm import Session

from app.db.models import Document, DocumentSummary, DocumentEntity, Paragraph, ParagraphEntity, ProcessingStatus
from app.services.text_extraction import extract_text, TextExtractionError
from app.services.chunking import split_into_paragraphs, ChunkingService
from app.services.embeddings import get_embeddings_service, EmbeddingGenerationError
from app.services.metadata_extraction import get_metadata_extraction_service, MetadataExtractionError
from app.services.ner import get_ner_service
from app.services.pdf_conversion import pdf_conversion_service
from app.utils.file_storage import get_file_storage
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class DocumentProcessingError(Exception):
    """Exception raised when document processing fails."""
    pass


class DocumentProcessor:
    """Service for processing uploaded documents."""

    def __init__(self):
        """Initialize document processor with required services."""
        self.embeddings_service = get_embeddings_service()
        self.metadata_service = get_metadata_extraction_service()
        self.ner_service = get_ner_service()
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

            # Step 0: Convert DOCX/XLSX to PDF (if needed)
            absolute_path = self.file_storage.get_absolute_path(document.storage_path)

            if document.file_type in ['docx', 'xlsx']:
                document.processing_step = "Converting to PDF"
                db.commit()
                logger.info(f"Step 0: Converting {document.file_type.upper()} to PDF: {document.original_filename}")

                try:
                    # Generate PDF path (replace extension)
                    pdf_path = str(absolute_path).rsplit('.', 1)[0] + '.pdf'

                    # Convert to PDF
                    pdf_conversion_service.convert_to_pdf(
                        input_path=str(absolute_path),
                        output_path=pdf_path,
                        file_type=document.file_type
                    )

                    # Delete original file
                    if os.path.exists(str(absolute_path)):
                        os.remove(str(absolute_path))
                        logger.info(f"Deleted original {document.file_type.upper()} file")

                    # Update document record with PDF path
                    # Update storage_path to relative path
                    relative_pdf_path = os.path.relpath(pdf_path, self.file_storage.storage_path)
                    document.storage_path = relative_pdf_path.replace('\\', '/')  # Use forward slashes
                    document.file_type = 'pdf'
                    db.commit()

                    # Update absolute_path for subsequent processing
                    absolute_path = self.file_storage.get_absolute_path(document.storage_path)
                    logger.info(f"Converted to PDF successfully: {pdf_path}")

                except Exception as e:
                    error_msg = f"PDF conversion failed: {str(e)}"
                    logger.error(error_msg)
                    document.processing_status = ProcessingStatus.ERROR
                    document.processing_step = None
                    document.error_message = error_msg
                    db.commit()
                    raise DocumentProcessingError(error_msg)

            # Step 1: Extract text from file
            document.processing_step = "Extracting text"
            db.commit()
            logger.info(f"Step 1: Extracting text from {document.original_filename}")
            text = extract_text(str(absolute_path), document.file_type)

            if not text or not text.strip():
                raise TextExtractionError("No text extracted from document")

            logger.info(f"Extracted {len(text)} characters")

            # Step 2: Extract structured metadata
            document.processing_step = "Extracting metadata"
            db.commit()
            logger.info(f"Step 2: Extracting metadata for {document.original_filename}")
            try:
                metadata = self.metadata_service.extract_metadata(
                    text=text,
                    filename=document.original_filename
                )
                logger.info(
                    f"Extracted metadata - Title: '{metadata['title']}', "
                    f"Date: {metadata['date']}, Description length: {len(metadata['description'])}"
                )
            except MetadataExtractionError as e:
                error_msg = f"Metadata extraction failed: {str(e)}"
                logger.error(error_msg)
                document.processing_status = ProcessingStatus.ERROR
                document.error_message = error_msg
                db.commit()
                raise DocumentProcessingError(error_msg)

            # Step 3: Embed summary (for search)
            logger.info(f"Step 3: Embedding summary")
            summary_embedding = self.embeddings_service.embed_text(metadata['summary'])

            # Save structured metadata to database
            summary = DocumentSummary(
                document_id=document.id,
                document_date=metadata['date'],
                title=metadata['title'],
                description=metadata['description'],
                summary=metadata['summary'],
                embedding=summary_embedding,
                model=self.metadata_service.model
            )
            db.add(summary)
            db.commit()
            logger.info(f"Saved structured metadata for document {document_id}")

            # Step 4: Extract document-level entities
            document.processing_step = "Extracting named entities"
            db.commit()
            logger.info(f"Step 4: Extracting entities from full document")
            # Use min_frequency from config for document-level entities
            doc_entities = self.ner_service.extract_entities(
                text,
                min_frequency=settings.ner_min_frequency
            )
            logger.info(f"Found {len(doc_entities)} unique entities in document")

            # Save document entities
            for (entity_text, entity_type), frequency in doc_entities.items():
                entity = DocumentEntity(
                    document_id=document.id,
                    entity_text=entity_text,
                    entity_type=entity_type,
                    frequency=frequency
                )
                db.add(entity)
            db.commit()
            logger.info(f"Saved {len(doc_entities)} entities for document {document_id}")

            # Step 5: Split into paragraphs (with bbox data for PDFs)
            logger.info(f"Step 5: Splitting text into paragraphs")
            logger.info(f"Document file type: {document.file_type}")
            logger.info(f"Document path: {absolute_path}")

            # For PDFs, extract paragraphs with bbox data directly
            if document.file_type == 'pdf':
                logger.info("=" * 60)
                logger.info("EXTRACTING PARAGRAPHS WITH BOUNDING BOX DATA FROM PDF")
                logger.info("=" * 60)
                chunking_service = ChunkingService()
                try:
                    chunks = chunking_service.extract_paragraphs_from_pdf(str(absolute_path))
                    logger.info(f"✓ Successfully extracted {len(chunks)} paragraphs with bbox data")
                    # Show sample chunk
                    if chunks:
                        sample = chunks[0]
                        logger.info(f"Sample chunk: bbox=({sample.bbox_x0}, {sample.bbox_y0}, {sample.bbox_x1}, {sample.bbox_y1}), page_size=({sample.page_width}x{sample.page_height})")
                except Exception as e:
                    logger.error("=" * 60)
                    logger.error(f"✗ BBOX EXTRACTION FAILED: {e}")
                    logger.error("=" * 60)
                    logger.warning(f"Falling back to text-based splitting (no bbox data)")
                    import traceback
                    logger.error(traceback.format_exc())
                    chunks = split_into_paragraphs(text)
            else:
                # For non-PDF files, use text-based splitting (no bbox data)
                logger.info(f"Using text-based splitting for {document.file_type} file (no bbox data)")
                chunks = split_into_paragraphs(text)
                logger.info(f"Created {len(chunks)} paragraph chunks")

            # Step 6: Extract paragraph-level entities and embed paragraphs
            logger.info(f"Step 6: Extracting entities from paragraphs and embedding")
            chunk_texts = [chunk.text for chunk in chunks]

            # Extract entities from each paragraph
            # Use min_frequency=1 for paragraphs (no filtering) since they're smaller chunks
            paragraph_entities_list = []
            for i, chunk_text in enumerate(chunk_texts):
                entities = self.ner_service.extract_entities(chunk_text, min_frequency=1)
                paragraph_entities_list.append(entities)

            total_paragraph_entities = sum(len(entities) for entities in paragraph_entities_list)
            logger.info(f"Found {total_paragraph_entities} unique entities across all paragraphs")

            # Embed paragraphs in batches
            document.processing_step = "Generating embeddings"
            db.commit()
            embeddings = self.embeddings_service.embed_batch(chunk_texts)

            # Step 7: Save paragraphs and their entities to database
            logger.info(f"Step 7: Saving {len(chunks)} paragraphs and entities to database")

            # Log bbox data for first few paragraphs
            bbox_count = sum(1 for c in chunks if c.bbox_x0 is not None)
            logger.info(f"Paragraphs with bbox data: {bbox_count}/{len(chunks)}")

            if chunks and len(chunks) > 0:
                # Log details for first 3 paragraphs
                for i in range(min(3, len(chunks))):
                    chunk = chunks[i]
                    logger.info(
                        f"  Paragraph {i}: page={chunk.page_number}, "
                        f"bbox=({chunk.bbox_x0:.2f}, {chunk.bbox_y0:.2f}, {chunk.bbox_x1:.2f}, {chunk.bbox_y1:.2f}), "
                        f"page_size=({chunk.page_width:.2f}x{chunk.page_height:.2f}), "
                        f"text_preview={chunk.text[:50]}..."
                        if chunk.bbox_x0 is not None
                        else f"  Paragraph {i}: NO BBOX DATA, text_preview={chunk.text[:50]}..."
                    )

            paragraphs = []
            for chunk, embedding in zip(chunks, embeddings):
                paragraph = Paragraph(
                    document_id=document.id,
                    paragraph_index=chunk.index,
                    text=chunk.text,
                    page_number=chunk.page_number,
                    bbox_x0=chunk.bbox_x0,
                    bbox_y0=chunk.bbox_y0,
                    bbox_x1=chunk.bbox_x1,
                    bbox_y1=chunk.bbox_y1,
                    page_width=chunk.page_width,
                    page_height=chunk.page_height,
                    embedding=embedding
                )
                paragraphs.append(paragraph)

            db.add_all(paragraphs)
            db.flush()  # Flush to get paragraph IDs

            # Now save paragraph entities
            all_paragraph_entities = []
            for paragraph, entities in zip(paragraphs, paragraph_entities_list):
                for (entity_text, entity_type), frequency in entities.items():
                    entity = ParagraphEntity(
                        paragraph_id=paragraph.id,
                        entity_text=entity_text,
                        entity_type=entity_type,
                        frequency=frequency
                    )
                    all_paragraph_entities.append(entity)

            db.add_all(all_paragraph_entities)
            db.commit()
            logger.info(
                f"Saved {len(paragraphs)} paragraphs and "
                f"{len(all_paragraph_entities)} paragraph entities for document {document_id}"
            )

            # Update status to COMPLETED
            document.processing_status = ProcessingStatus.COMPLETED
            document.processing_step = None  # Clear step when completed
            db.commit()

            logger.info(f"Successfully processed document {document_id}: {document.original_filename}")

        except TextExtractionError as e:
            error_msg = f"Text extraction failed: {str(e)}"
            logger.error(error_msg)
            document.processing_status = ProcessingStatus.ERROR
            document.processing_step = None  # Clear step on error
            document.error_message = error_msg
            db.commit()
            raise DocumentProcessingError(error_msg)

        except EmbeddingGenerationError as e:
            error_msg = f"Embedding generation failed: {str(e)}. This is usually an OpenAI API issue."
            logger.error(f"Embedding error for document {document_id}: {e}", exc_info=True)
            document.processing_status = ProcessingStatus.ERROR
            document.processing_step = None  # Clear step on error
            document.error_message = error_msg
            db.commit()
            raise DocumentProcessingError(error_msg)

        except Exception as e:
            error_msg = f"Processing failed: {str(e)}"
            logger.error(f"Error processing document {document_id}: {e}", exc_info=True)
            document.processing_status = ProcessingStatus.ERROR
            document.processing_step = None  # Clear step on error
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
