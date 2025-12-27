"""Text chunking service for creating paragraph-level segments."""
import logging
import re
from typing import Optional
from dataclasses import dataclass

import tiktoken

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    """Represents a text chunk/paragraph."""
    index: int
    text: str
    page_number: Optional[int] = None
    token_count: int = 0

    # Bounding box coordinates in PDF points (72 DPI)
    bbox_x0: Optional[float] = None
    bbox_y0: Optional[float] = None
    bbox_x1: Optional[float] = None
    bbox_y1: Optional[float] = None
    page_width: Optional[float] = None
    page_height: Optional[float] = None


class ChunkingService:
    """Service for splitting text into chunks suitable for embedding."""

    def __init__(
        self,
        max_chunk_tokens: int = 512,
        min_chunk_tokens: int = 50,
        encoding_name: str = "cl100k_base"
    ):
        """
        Initialize chunking service.

        Args:
            max_chunk_tokens: Maximum tokens per chunk
            min_chunk_tokens: Minimum tokens per chunk
            encoding_name: Tiktoken encoding name for token counting
        """
        self.max_chunk_tokens = max_chunk_tokens
        self.min_chunk_tokens = min_chunk_tokens
        self.encoding = tiktoken.get_encoding(encoding_name)

    def count_tokens(self, text: str) -> int:
        """Count tokens in text using tiktoken."""
        return len(self.encoding.encode(text))

    def extract_page_number(self, text: str) -> Optional[int]:
        """Extract page number from text like '[Page 5]'."""
        match = re.match(r'\[Page (\d+)\]', text)
        if match:
            return int(match.group(1))
        return None

    def split_into_paragraphs(self, text: str) -> list[Chunk]:
        """
        Split text into paragraph-level chunks.

        Strategy:
        1. Split by page markers [Page N]
        2. Within each page, split by double newlines (paragraphs)
        3. Merge small paragraphs or split large ones to stay within token limits

        Args:
            text: Full document text

        Returns:
            List of Chunk objects
        """
        chunks = []
        current_page = None
        chunk_index = 0

        # Split by page markers
        page_sections = re.split(r'(\[Page \d+\])', text)

        current_text = ""
        for section in page_sections:
            section = section.strip()
            if not section:
                continue

            # Check if this is a page marker
            page_num = self.extract_page_number(section)
            if page_num is not None:
                current_page = page_num
                continue

            # This is actual content
            # Split by double newlines (paragraphs)
            paragraphs = [p.strip() for p in re.split(r'\n\s*\n', section) if p.strip()]

            for para in paragraphs:
                token_count = self.count_tokens(para)

                # If paragraph is too large, split it further
                if token_count > self.max_chunk_tokens:
                    sub_chunks = self._split_large_paragraph(para, current_page)
                    for sub_chunk in sub_chunks:
                        chunks.append(Chunk(
                            index=chunk_index,
                            text=sub_chunk,
                            page_number=current_page,
                            token_count=self.count_tokens(sub_chunk)
                        ))
                        chunk_index += 1

                # If paragraph is too small and we have accumulated text, add to current
                elif token_count < self.min_chunk_tokens and current_text:
                    combined = f"{current_text}\n\n{para}"
                    combined_tokens = self.count_tokens(combined)

                    if combined_tokens <= self.max_chunk_tokens:
                        current_text = combined
                    else:
                        # Flush current text as a chunk
                        chunks.append(Chunk(
                            index=chunk_index,
                            text=current_text,
                            page_number=current_page,
                            token_count=self.count_tokens(current_text)
                        ))
                        chunk_index += 1
                        current_text = para

                # Paragraph is good size
                else:
                    # Flush any accumulated text first
                    if current_text:
                        chunks.append(Chunk(
                            index=chunk_index,
                            text=current_text,
                            page_number=current_page,
                            token_count=self.count_tokens(current_text)
                        ))
                        chunk_index += 1
                        current_text = ""

                    # Add this paragraph as a chunk
                    chunks.append(Chunk(
                        index=chunk_index,
                        text=para,
                        page_number=current_page,
                        token_count=token_count
                    ))
                    chunk_index += 1

        # Don't forget any remaining accumulated text
        if current_text:
            chunks.append(Chunk(
                index=chunk_index,
                text=current_text,
                page_number=current_page,
                token_count=self.count_tokens(current_text)
            ))

        logger.info(f"Created {len(chunks)} chunks from text")
        return chunks

    def _split_large_paragraph(self, text: str, page_number: Optional[int]) -> list[str]:
        """
        Split a large paragraph into smaller chunks by sentences.

        Args:
            text: Large paragraph text
            page_number: Page number for logging

        Returns:
            List of smaller text chunks
        """
        # Split by sentence-ending punctuation
        sentences = re.split(r'([.!?]+\s+)', text)

        # Recombine sentences with their punctuation
        full_sentences = []
        for i in range(0, len(sentences) - 1, 2):
            if i + 1 < len(sentences):
                full_sentences.append(sentences[i] + sentences[i + 1])
            else:
                full_sentences.append(sentences[i])

        # If there's a remaining odd element
        if len(sentences) % 2 == 1:
            full_sentences.append(sentences[-1])

        # Combine sentences into chunks that fit within max_chunk_tokens
        chunks = []
        current_chunk = ""

        for sentence in full_sentences:
            sentence = sentence.strip()
            if not sentence:
                continue

            test_chunk = f"{current_chunk} {sentence}".strip() if current_chunk else sentence
            token_count = self.count_tokens(test_chunk)

            if token_count <= self.max_chunk_tokens:
                current_chunk = test_chunk
            else:
                # Save current chunk and start new one
                if current_chunk:
                    chunks.append(current_chunk)
                current_chunk = sentence

        # Add remaining chunk
        if current_chunk:
            chunks.append(current_chunk)

        return chunks

    def extract_paragraphs_from_pdf(self, pdf_path: str) -> list[Chunk]:
        """
        Extract paragraphs with bounding box data from a PDF file.

        Uses PyMuPDF to extract text blocks with their coordinates.

        Args:
            pdf_path: Path to PDF file

        Returns:
            List of Chunk objects with bbox data

        Raises:
            RuntimeError: If PyMuPDF not available
        """
        if not PYMUPDF_AVAILABLE:
            raise RuntimeError("PyMuPDF (fitz) not available. Install with: pip install PyMuPDF")

        logger.info(f"Extracting paragraphs with bbox data from: {pdf_path}")

        try:
            doc = fitz.open(pdf_path)
            chunks = []
            chunk_index = 0
            num_pages = len(doc)

            for page_num in range(num_pages):
                page = doc[page_num]
                page_rect = page.rect
                page_width = page_rect.width
                page_height = page_rect.height

                # Extract text with dict format to get spans with accurate bbox
                text_dict = page.get_text("dict")

                for block in text_dict.get("blocks", []):
                    if block.get("type") != 0:  # Skip non-text blocks (images, etc.)
                        continue

                    for line in block.get("lines", []):
                        # Collect all spans in this line
                        line_text = ""
                        line_bbox = None

                        for span in line.get("spans", []):
                            span_text = span.get("text", "").strip()
                            if not span_text:
                                continue

                            line_text += span_text + " "

                            # Expand bbox to include this span
                            span_bbox = span.get("bbox")
                            if span_bbox:
                                if line_bbox is None:
                                    line_bbox = list(span_bbox)
                                else:
                                    # Merge bboxes
                                    line_bbox[0] = min(line_bbox[0], span_bbox[0])  # x0
                                    line_bbox[1] = min(line_bbox[1], span_bbox[1])  # y0
                                    line_bbox[2] = max(line_bbox[2], span_bbox[2])  # x1
                                    line_bbox[3] = max(line_bbox[3], span_bbox[3])  # y1

                        line_text = line_text.strip()
                        if not line_text or not line_bbox:
                            continue

                        # Create chunk for this line
                        chunk = Chunk(
                            index=chunk_index,
                            text=line_text,
                            page_number=page_num,
                            token_count=self.count_tokens(line_text),
                            bbox_x0=line_bbox[0],
                            bbox_y0=line_bbox[1],
                            bbox_x1=line_bbox[2],
                            bbox_y1=line_bbox[3],
                            page_width=page_width,
                            page_height=page_height
                        )
                        chunks.append(chunk)
                        chunk_index += 1

            doc.close()
            logger.info(f"Extracted {len(chunks)} paragraphs with bbox data from {num_pages} pages")
            return chunks

        except Exception as e:
            logger.error(f"Failed to extract paragraphs from PDF: {e}")
            raise


def split_into_paragraphs(
    text: str,
    max_chunk_tokens: int = 512,
    min_chunk_tokens: int = 50
) -> list[Chunk]:
    """
    Convenience function to split text into paragraphs.

    Args:
        text: Full document text
        max_chunk_tokens: Maximum tokens per chunk
        min_chunk_tokens: Minimum tokens per chunk

    Returns:
        List of Chunk objects
    """
    service = ChunkingService(
        max_chunk_tokens=max_chunk_tokens,
        min_chunk_tokens=min_chunk_tokens
    )
    return service.split_into_paragraphs(text)
