"""Diagnostic and repair tool for corrupted zero-vector embeddings."""
import logging
from uuid import UUID
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.models import Document, DocumentSummary, Paragraph, ProcessingStatus
from app.config import get_settings
from app.services.document_processor import get_document_processor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

settings = get_settings()
engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine)


def is_zero_vector(embedding) -> bool:
    """Check if an embedding is a zero-vector."""
    if not embedding:
        return True
    return all(v == 0.0 for v in embedding)


def find_corrupted_documents():
    """Find all documents with zero-vector embeddings."""
    db = SessionLocal()
    try:
        print("\n" + "=" * 80)
        print("SCANNING FOR CORRUPTED EMBEDDINGS")
        print("=" * 80)

        # Check document summaries
        summaries = db.query(DocumentSummary).join(Document).all()
        corrupted_summaries = []

        for summary in summaries:
            if is_zero_vector(summary.embedding):
                corrupted_summaries.append(summary)

        if corrupted_summaries:
            print(f"\n❌ Found {len(corrupted_summaries)} document(s) with zero-vector summary embeddings:\n")
            for summary in corrupted_summaries:
                doc = summary.document
                print(f"   📄 {doc.original_filename}")
                print(f"      Document ID: {doc.id}")
                print(f"      Status: {doc.processing_status.value}")
                print(f"      Case: {doc.case_id}")
                if doc.error_message:
                    print(f"      Error: {doc.error_message}")
                print()

        # Check paragraphs
        print("🔍 Checking paragraph embeddings...")
        paragraphs = db.query(Paragraph).limit(1000).all()  # Sample check
        corrupted_paragraphs = []

        for para in paragraphs:
            if is_zero_vector(para.embedding):
                corrupted_paragraphs.append(para)

        if corrupted_paragraphs:
            print(f"❌ Found {len(corrupted_paragraphs)} paragraph(s) with zero-vector embeddings\n")
            # Group by document
            doc_para_count = {}
            for para in corrupted_paragraphs:
                doc_para_count[para.document_id] = doc_para_count.get(para.document_id, 0) + 1

            for doc_id, count in doc_para_count.items():
                doc = db.query(Document).filter(Document.id == doc_id).first()
                if doc:
                    print(f"   📄 {doc.original_filename}: {count} corrupted paragraphs")

        print("=" * 80)

        return corrupted_summaries, corrupted_paragraphs

    finally:
        db.close()


def repair_document(document_id: UUID):
    """Re-process a document to fix corrupted embeddings."""
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        if not doc:
            print(f"❌ Document {document_id} not found")
            return False

        print(f"\n🔧 Repairing: {doc.original_filename}")

        # Delete existing summary and paragraphs
        deleted_summaries = db.query(DocumentSummary).filter(DocumentSummary.document_id == document_id).delete()
        deleted_paragraphs = db.query(Paragraph).filter(Paragraph.document_id == document_id).delete()

        print(f"   Deleted {deleted_summaries} summary and {deleted_paragraphs} paragraphs")

        # Reset status to PENDING
        doc.processing_status = ProcessingStatus.PENDING
        doc.error_message = None
        db.commit()

        print("   Re-processing document...")

        # Re-process
        processor = get_document_processor()
        processor.process_document(document_id, db)

        print(f"✅ Successfully repaired {doc.original_filename}")
        return True

    except Exception as e:
        logger.error(f"Failed to repair document {document_id}: {e}", exc_info=True)
        print(f"❌ Failed to repair document: {e}")
        db.rollback()
        return False
    finally:
        db.close()


def main():
    print("\n" + "█" * 80)
    print("█" + " " * 78 + "█")
    print("█" + " " * 20 + "EMBEDDING REPAIR TOOL" + " " * 37 + "█")
    print("█" + " " * 78 + "█")
    print("█" * 80)

    corrupted_summaries, corrupted_paragraphs = find_corrupted_documents()

    if not corrupted_summaries and not corrupted_paragraphs:
        print("\n✅ No corrupted embeddings found! Your database is healthy.\n")
        return

    print("\n" + "=" * 80)
    print("REPAIR OPTIONS")
    print("=" * 80)

    if corrupted_summaries:
        print(f"\nFound {len(corrupted_summaries)} document(s) with corrupted embeddings.")
        print("\nThese documents appear as COMPLETED but cannot be found by Q&A search.")
        print("They need to be re-processed to generate valid embeddings.")
        print("\nDo you want to repair them? (y/n): ", end="")

        response = input().strip().lower()
        if response == 'y':
            print("\n" + "=" * 80)
            print("REPAIRING DOCUMENTS")
            print("=" * 80)

            success_count = 0
            for summary in corrupted_summaries:
                if repair_document(summary.document_id):
                    success_count += 1

            print("\n" + "=" * 80)
            print(f"REPAIR COMPLETE: {success_count}/{len(corrupted_summaries)} documents successfully repaired")
            print("=" * 80)

            if success_count == len(corrupted_summaries):
                print("\n✅ All documents have been repaired!")
                print("   You should now be able to find these documents in Q&A searches.\n")
            else:
                print("\n⚠️  Some documents failed to repair. Check the logs above for details.\n")
        else:
            print("\nSkipping repair. Documents will remain corrupted.")
            print("You can run this script again anytime to repair them.\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  Repair cancelled by user.\n")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        print(f"\n❌ Unexpected error: {e}\n")
