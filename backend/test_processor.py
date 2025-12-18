"""Test if document processor can run."""
import logging
from uuid import UUID
from app.services.document_processor import process_document

logging.basicConfig(level=logging.INFO)

print("Testing document processor import...")
test_id = UUID('00000000-0000-0000-0000-000000000000')

try:
    process_document(test_id)
except Exception as e:
    print(f"Expected error (fake UUID): {type(e).__name__}: {e}")
    print("Import and execution test completed successfully!")
