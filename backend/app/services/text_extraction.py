"""Text extraction service for various document formats."""
import logging
from pathlib import Path
from typing import Optional

from pypdf import PdfReader
from docx import Document
from openpyxl import load_workbook

from app.services.ocr import get_ocr_service
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class TextExtractionError(Exception):
    """Exception raised when text extraction fails."""
    pass


def extract_from_pdf(file_path: str) -> str:
    """
    Extract text from PDF file, using OCR if needed for scanned documents.

    Args:
        file_path: Path to PDF file

    Returns:
        Extracted text content

    Raises:
        TextExtractionError: If extraction fails
    """
    try:
        # First, try regular text extraction
        reader = PdfReader(file_path)
        text_parts = []

        for page_num, page in enumerate(reader.pages, start=1):
            try:
                page_text = page.extract_text()
                if page_text.strip():
                    text_parts.append(f"[Page {page_num}]\n{page_text}")
            except Exception as e:
                logger.warning(f"Failed to extract text from page {page_num}: {e}")
                continue

        # If regular extraction yielded text, use it
        if text_parts:
            extracted_text = "\n\n".join(text_parts)

            # Calculate average text per page
            avg_chars_per_page = len(extracted_text) / len(reader.pages)

            # If we got very little text per page, it might be scanned
            # Try OCR if enabled and text is sparse
            if settings.ocr_enabled and avg_chars_per_page < settings.ocr_text_density_threshold:
                logger.info(
                    f"Low text density detected ({avg_chars_per_page:.1f} chars/page), "
                    "attempting OCR"
                )
                try:
                    ocr_service = get_ocr_service()
                    ocr_text = ocr_service.extract_text_from_scanned_pdf(file_path)

                    if ocr_text and len(ocr_text) > len(extracted_text):
                        logger.info("OCR produced more text, using OCR result")
                        return ocr_text
                except Exception as ocr_error:
                    logger.warning(f"OCR failed, using regular extraction: {ocr_error}")

            return extracted_text

        # If no text was extracted, try OCR if enabled
        if settings.ocr_enabled:
            logger.info("No text extracted by regular method, attempting OCR")
            try:
                ocr_service = get_ocr_service()
                ocr_text = ocr_service.extract_text_from_scanned_pdf(file_path)

                if ocr_text:
                    logger.info("OCR successful, using OCR result")
                    return ocr_text
            except Exception as ocr_error:
                logger.error(f"OCR extraction failed: {ocr_error}")

        # If we got here, no text was extracted
        raise TextExtractionError("No text could be extracted from PDF")

    except TextExtractionError:
        raise
    except Exception as e:
        raise TextExtractionError(f"Failed to extract text from PDF: {e}")


def extract_from_docx(file_path: str) -> str:
    """
    Extract text from DOCX file.

    Args:
        file_path: Path to DOCX file

    Returns:
        Extracted text content

    Raises:
        TextExtractionError: If extraction fails
    """
    try:
        doc = Document(file_path)
        paragraphs = []

        for para in doc.paragraphs:
            if para.text.strip():
                paragraphs.append(para.text)

        # Also extract text from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)

        if not paragraphs:
            raise TextExtractionError("No text could be extracted from DOCX")

        return "\n\n".join(paragraphs)

    except Exception as e:
        raise TextExtractionError(f"Failed to extract text from DOCX: {e}")


def extract_from_xlsx(file_path: str, max_sheets: int = 10) -> str:
    """
    Extract text from XLSX file.

    Args:
        file_path: Path to XLSX file
        max_sheets: Maximum number of sheets to process

    Returns:
        Extracted text content

    Raises:
        TextExtractionError: If extraction fails
    """
    try:
        workbook = load_workbook(file_path, read_only=True, data_only=True)
        text_parts = []

        for sheet_name in workbook.sheetnames[:max_sheets]:
            sheet = workbook[sheet_name]
            sheet_text = [f"[Sheet: {sheet_name}]"]

            for row in sheet.iter_rows(values_only=True):
                # Filter out None and empty cells
                row_values = [str(cell).strip() for cell in row if cell is not None and str(cell).strip()]
                if row_values:
                    sheet_text.append(" | ".join(row_values))

            if len(sheet_text) > 1:  # More than just the sheet name
                text_parts.append("\n".join(sheet_text))

        workbook.close()

        if not text_parts:
            raise TextExtractionError("No text could be extracted from XLSX")

        return "\n\n".join(text_parts)

    except Exception as e:
        raise TextExtractionError(f"Failed to extract text from XLSX: {e}")


def extract_text(file_path: str, file_type: Optional[str] = None) -> str:
    """
    Extract text from a document file.

    Args:
        file_path: Path to the document
        file_type: File type (pdf, docx, xlsx). If None, inferred from extension

    Returns:
        Extracted text content

    Raises:
        TextExtractionError: If extraction fails or file type is unsupported
    """
    path = Path(file_path)

    if not path.exists():
        raise TextExtractionError(f"File not found: {file_path}")

    # Determine file type
    if file_type is None:
        file_type = path.suffix.lower().lstrip('.')

    # Map of file types to extraction functions
    extractors = {
        'pdf': extract_from_pdf,
        'docx': extract_from_docx,
        'doc': extract_from_docx,  # Try docx extractor for .doc files too
        'xlsx': extract_from_xlsx,
        'xls': extract_from_xlsx,  # Try xlsx extractor for .xls files too
    }

    extractor = extractors.get(file_type)
    if not extractor:
        raise TextExtractionError(
            f"Unsupported file type: {file_type}. Supported types: {', '.join(extractors.keys())}"
        )

    logger.info(f"Extracting text from {file_type} file: {file_path}")
    text = extractor(file_path)
    logger.info(f"Extracted {len(text)} characters from {path.name}")

    return text


def get_supported_file_types() -> list[str]:
    """Get list of supported file types for text extraction."""
    return ['pdf', 'docx', 'doc', 'xlsx', 'xls']
