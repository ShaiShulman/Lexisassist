"""OCR service for extracting text from scanned PDFs."""
import logging
import io
from typing import Optional, List
from pathlib import Path
from dataclasses import dataclass

# Optional imports - OCR features require these dependencies
try:
    import fitz  # PyMuPDF
    import pytesseract
    from PIL import Image
    OCR_DEPENDENCIES_AVAILABLE = True
except ImportError as e:
    OCR_DEPENDENCIES_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning(f"OCR dependencies not available: {e}. OCR features will be disabled.")
    fitz = None
    pytesseract = None
    Image = None

from app.config import get_settings

logger = logging.getLogger(__name__)

settings = get_settings()


@dataclass
class BoundingBox:
    """Bounding box coordinates for text in PDF points (72 DPI)."""
    x0: float  # Left edge
    y0: float  # Bottom edge (PDF coordinates)
    x1: float  # Right edge
    y1: float  # Top edge (PDF coordinates)
    text: str
    confidence: int


@dataclass
class OCRResult:
    """Result from OCR extraction including text and bounding boxes."""
    text: str
    page_number: int
    page_width: float
    page_height: float
    bounding_boxes: List[BoundingBox]


class OCRService:
    """Service for OCR processing of scanned PDFs."""

    def __init__(
        self,
        tesseract_path: Optional[str] = None,
        languages: Optional[str] = None,
        dpi: Optional[int] = None,
        confidence_threshold: Optional[int] = None
    ):
        """
        Initialize OCR service.

        Args:
            tesseract_path: Path to Tesseract executable
            languages: OCR languages (e.g., 'eng+heb')
            dpi: DPI for image rendering
            confidence_threshold: Minimum confidence score (0-100)
        """
        if not OCR_DEPENDENCIES_AVAILABLE:
            logger.warning("OCR service initialized but dependencies are not available")

        self.tesseract_path = tesseract_path or settings.tesseract_path
        self.languages = languages or settings.ocr_languages
        self.dpi = dpi or settings.ocr_dpi
        self.confidence_threshold = confidence_threshold or settings.ocr_confidence_threshold

        # Configure Tesseract
        if self.tesseract_path and pytesseract:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_path

    def _check_text_quality(self, text: str) -> float:
        """
        Check quality of extracted text (0.0 = garbage, 1.0 = clean).

        Detects garbled text common in scanned PDFs with embedded poor OCR.

        Args:
            text: Extracted text

        Returns:
            Quality score (0.0 to 1.0)
        """
        if not text or len(text) < 10:
            return 0.0

        # Count alphanumeric vs special characters
        alphanumeric = sum(c.isalnum() or c.isspace() for c in text)
        total = len(text)

        quality = alphanumeric / total if total > 0 else 0.0
        return quality

    def detect_scanned_pdf(self, pdf_path: str, text_threshold: Optional[int] = None) -> bool:
        """
        Detect if a PDF is scanned using multiple heuristics.

        Detection criteria:
        1. Text density: Low characters per page
        2. Image presence: Pages contain large images
        3. Text quality: Extracted text is garbled

        Args:
            pdf_path: Path to PDF file
            text_threshold: Minimum characters per page (uses settings if None)

        Returns:
            True if PDF appears to be scanned
        """
        if not OCR_DEPENDENCIES_AVAILABLE:
            return False

        text_threshold = text_threshold or settings.ocr_text_density_threshold

        try:
            doc = fitz.open(pdf_path)

            # Check first 3 pages (or all if fewer)
            pages_to_check = min(3, len(doc))
            total_text_length = 0
            total_image_area = 0
            total_page_area = 0
            low_quality_pages = 0

            for page_num in range(pages_to_check):
                page = doc[page_num]

                # 1. Check text density
                text = page.get_text()
                total_text_length += len(text.strip())

                # 2. Check text quality
                text_quality = self._check_text_quality(text)
                if text_quality < 0.7:  # Less than 70% clean text
                    low_quality_pages += 1

                # 3. Check for images (if enabled)
                if settings.ocr_use_image_detection:
                    page_rect = page.rect
                    page_area = page_rect.width * page_rect.height
                    total_page_area += page_area

                    # Get all images on the page
                    images = page.get_images()
                    for img in images:
                        try:
                            # Get image dimensions
                            xref = img[0]
                            base_image = doc.extract_image(xref)
                            image_bbox = page.get_image_bbox(img)

                            if image_bbox:
                                img_area = (image_bbox.width * image_bbox.height)
                                total_image_area += img_area
                        except Exception:
                            # Skip problematic images
                            continue

            doc.close()

            # Calculate metrics
            avg_text_per_page = total_text_length / pages_to_check
            low_text_density = avg_text_per_page < text_threshold

            image_area_ratio = (
                total_image_area / total_page_area
                if total_page_area > 0
                else 0.0
            )
            has_large_images = (
                settings.ocr_use_image_detection
                and image_area_ratio >= settings.ocr_min_image_area_ratio
            )

            low_text_quality = (low_quality_pages / pages_to_check) > 0.5

            # Hybrid decision
            # Consider scanned if:
            # - Low text density AND (large images OR low quality)
            # - OR very low text density (< 20 chars/page)
            is_scanned = (
                (low_text_density and (has_large_images or low_text_quality))
                or avg_text_per_page < 20
            )

            # Log decision
            logger.info(
                f"Scanned PDF detection: "
                f"text_density={avg_text_per_page:.1f} chars/page, "
                f"image_ratio={image_area_ratio:.2%}, "
                f"low_quality_pages={low_quality_pages}/{pages_to_check}, "
                f"is_scanned={is_scanned}"
            )

            return is_scanned

        except Exception as e:
            logger.error(f"Error detecting scanned PDF: {e}", exc_info=True)
            return False

    def ocr_image(self, image) -> str:
        """
        Perform OCR on a PIL Image.

        Args:
            image: PIL Image object

        Returns:
            Extracted text
        """
        if not OCR_DEPENDENCIES_AVAILABLE:
            raise RuntimeError("OCR dependencies not available")

        try:
            # Perform OCR with specified languages
            text = pytesseract.image_to_string(
                image,
                lang=self.languages,
                config=f'--psm 1'  # Automatic page segmentation with OSD
            )

            # Get confidence data
            data = pytesseract.image_to_data(
                image,
                lang=self.languages,
                output_type=pytesseract.Output.DICT
            )

            # Filter by confidence if needed
            if self.confidence_threshold > 0:
                filtered_words = []
                for i, conf in enumerate(data['conf']):
                    if conf != -1 and int(conf) >= self.confidence_threshold:
                        filtered_words.append(data['text'][i])

                if filtered_words:
                    logger.debug(
                        f"Filtered OCR text by confidence >= {self.confidence_threshold}%"
                    )

            return text.strip()

        except Exception as e:
            logger.error(f"Error performing OCR on image: {e}")
            return ""

    def extract_text_from_scanned_pdf(self, pdf_path: str) -> str:
        """
        Extract text from a scanned PDF using OCR (legacy method).

        Args:
            pdf_path: Path to PDF file

        Returns:
            Combined OCR text from all pages
        """
        ocr_results = self.extract_text_with_bboxes(pdf_path)
        all_text = []

        for result in ocr_results:
            all_text.append(f"\n--- Page {result.page_number + 1} ---\n")
            all_text.append(result.text)

        return "\n".join(all_text)

    def extract_text_with_bboxes(self, pdf_path: str) -> List[OCRResult]:
        """
        Extract text and bounding boxes from a scanned PDF using OCR.

        Args:
            pdf_path: Path to PDF file

        Returns:
            List of OCRResult objects (one per page) with text and bounding boxes
        """
        if not OCR_DEPENDENCIES_AVAILABLE:
            raise RuntimeError("OCR dependencies not available. Install pytesseract, PyMuPDF, and Pillow.")

        logger.info(f"Starting OCR extraction with bounding boxes from: {pdf_path}")
        logger.debug(f"OCR config: DPI={self.dpi}, langs={self.languages}, threshold={self.confidence_threshold}%")

        try:
            logger.debug("Opening PDF with PyMuPDF...")
            doc = fitz.open(pdf_path)
            total_pages = len(doc)
            logger.info(f"PDF opened: {total_pages} pages")
            ocr_results = []

            for page_num in range(total_pages):
                logger.debug(f"[OCR Page {page_num + 1}/{total_pages}] Starting...")
                page = doc[page_num]

                # Get PDF page dimensions (in points, 72 DPI)
                page_rect = page.rect
                page_width_pts = page_rect.width
                page_height_pts = page_rect.height

                # Render page to image at specified DPI
                logger.debug(f"[OCR Page {page_num + 1}] Rendering at {self.dpi} DPI...")
                zoom = self.dpi / 72  # Convert to zoom factor
                mat = fitz.Matrix(zoom, zoom)
                pix = page.get_pixmap(matrix=mat)
                img_width_px = pix.width
                img_height_px = pix.height
                logger.debug(f"[OCR Page {page_num + 1}] Rendered: {img_width_px}x{img_height_px} pixels")

                # Convert pixmap to PIL Image
                logger.debug(f"[OCR Page {page_num + 1}] Converting to PIL Image...")
                img_data = pix.tobytes("png")
                image = Image.open(io.BytesIO(img_data))
                logger.debug(f"[OCR Page {page_num + 1}] Image ready, starting Tesseract OCR...")

                # Perform OCR with bounding box data
                data = pytesseract.image_to_data(
                    image,
                    lang=self.languages,
                    output_type=pytesseract.Output.DICT
                )

                # Extract text
                page_text_words = []
                bounding_boxes = []

                # Process each detected word
                for i in range(len(data['text'])):
                    conf = int(data['conf'][i])
                    text = data['text'][i].strip()

                    # Skip empty text or low confidence
                    if not text or conf < self.confidence_threshold:
                        continue

                    page_text_words.append(text)

                    # Get bounding box in image coordinates (pixels, top-left origin)
                    x_px = data['left'][i]
                    y_px = data['top'][i]
                    w_px = data['width'][i]
                    h_px = data['height'][i]

                    # Convert to PDF coordinates (points, bottom-left origin)
                    # Scale from pixels to points
                    scale_x = page_width_pts / img_width_px
                    scale_y = page_height_pts / img_height_px

                    x0_pts = x_px * scale_x
                    y1_pts = page_height_pts - (y_px * scale_y)  # Flip Y axis
                    x1_pts = (x_px + w_px) * scale_x
                    y0_pts = page_height_pts - ((y_px + h_px) * scale_y)  # Flip Y axis

                    bbox = BoundingBox(
                        x0=x0_pts,
                        y0=y0_pts,
                        x1=x1_pts,
                        y1=y1_pts,
                        text=text,
                        confidence=conf
                    )
                    bounding_boxes.append(bbox)

                page_text = " ".join(page_text_words)
                logger.debug(f"[OCR Page {page_num + 1}] Extracted {len(page_text)} chars, {len(bounding_boxes)} bboxes")

                result = OCRResult(
                    text=page_text,
                    page_number=page_num,
                    page_width=page_width_pts,
                    page_height=page_height_pts,
                    bounding_boxes=bounding_boxes
                )
                ocr_results.append(result)

            doc.close()

            total_chars = sum(len(r.text) for r in ocr_results)
            total_boxes = sum(len(r.bounding_boxes) for r in ocr_results)
            logger.info(
                f"OCR extraction complete: {total_chars} total characters, "
                f"{total_boxes} bounding boxes from {total_pages} pages"
            )

            return ocr_results

        except Exception as e:
            logger.error(f"Error extracting text from scanned PDF: {e}", exc_info=True)
            raise

    def process_pdf(self, pdf_path: str) -> str:
        """
        Process a PDF file, using OCR if needed.

        This method:
        1. Checks if PDF is scanned
        2. If scanned and OCR is enabled, performs OCR
        3. If not scanned, returns empty string (caller should use regular extraction)

        Args:
            pdf_path: Path to PDF file

        Returns:
            OCR text if scanned, empty string otherwise
        """
        if not settings.ocr_enabled:
            logger.info("OCR is disabled in settings")
            return ""

        if not OCR_DEPENDENCIES_AVAILABLE:
            logger.warning("OCR is enabled but dependencies are not available")
            return ""

        # Check if PDF is scanned
        if self.detect_scanned_pdf(pdf_path):
            logger.info("PDF is scanned, performing OCR")
            return self.extract_text_from_scanned_pdf(pdf_path)
        else:
            logger.info("PDF has extractable text, OCR not needed")
            return ""


# Singleton instance
_ocr_service = None


def get_ocr_service() -> OCRService:
    """Get singleton OCR service instance."""
    global _ocr_service
    if _ocr_service is None:
        _ocr_service = OCRService()
    return _ocr_service
