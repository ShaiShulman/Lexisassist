"""Script to delete all documents from the system (for clean slate before re-import)."""
import os
import sys

# Add parent directory to path to import app modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.db.session import SessionLocal
from app.db.models import Document, Paragraph, QueryCitation, DocumentSummary, DocumentEntity, ParagraphEntity
from app.config import get_settings
from app.utils.file_storage import get_file_storage


def delete_all_documents():
    """Delete all documents from database and filesystem."""
    db = SessionLocal()
    settings = get_settings()
    file_storage = get_file_storage()

    try:
        # Get all documents
        documents = db.query(Document).all()

        print(f"Found {len(documents)} documents to delete")

        if len(documents) == 0:
            print("No documents to delete")
            return

        # Delete physical files
        deleted_files = 0
        for doc in documents:
            try:
                file_path = file_storage.get_absolute_path(doc.storage_path)
                if os.path.exists(str(file_path)):
                    os.remove(str(file_path))
                    deleted_files += 1
                    print(f"Deleted file: {file_path}")
                else:
                    print(f"File not found (skipping): {file_path}")
            except Exception as e:
                print(f"Error deleting file {doc.storage_path}: {e}")

        print(f"\nDeleted {deleted_files} physical files")

        # Delete database records
        # Order matters due to foreign key constraints
        print("\nDeleting database records...")

        # Delete paragraph entities first
        paragraph_entities_count = db.query(ParagraphEntity).delete()
        print(f"Deleted {paragraph_entities_count} paragraph entities")

        # Delete paragraphs
        paragraphs_count = db.query(Paragraph).delete()
        print(f"Deleted {paragraphs_count} paragraphs")

        # Delete query citations
        citations_count = db.query(QueryCitation).delete()
        print(f"Deleted {citations_count} query citations")

        # Delete document entities
        doc_entities_count = db.query(DocumentEntity).delete()
        print(f"Deleted {doc_entities_count} document entities")

        # Delete document summaries
        summaries_count = db.query(DocumentSummary).delete()
        print(f"Deleted {summaries_count} document summaries")

        # Delete documents
        documents_count = db.query(Document).delete()
        print(f"Deleted {documents_count} documents")

        # Commit all changes
        db.commit()
        print("\n✅ All documents deleted successfully!")
        print(f"   - {deleted_files} files removed from storage")
        print(f"   - {documents_count} document records deleted")
        print(f"   - {paragraphs_count} paragraph records deleted")
        print(f"   - {citations_count} citation records deleted")

    except Exception as e:
        db.rollback()
        print(f"\n❌ Error during deletion: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print("=" * 60)
    print("DELETE ALL DOCUMENTS")
    print("=" * 60)
    print("\nWARNING: This will permanently delete:")
    print("  - All document files from storage")
    print("  - All document metadata from database")
    print("  - All paragraphs, entities, and citations")
    print("\nThis action CANNOT be undone!\n")

    confirm = input("Type 'DELETE ALL' to confirm: ")

    if confirm == 'DELETE ALL':
        print("\nProceeding with deletion...")
        delete_all_documents()
    else:
        print("\nCancelled. No documents were deleted.")
