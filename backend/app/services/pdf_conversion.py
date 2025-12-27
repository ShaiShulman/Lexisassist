"""PDF conversion service for converting DOCX and XLSX files to PDF format."""

import os
import logging
from typing import Optional
from pathlib import Path

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, PageBreak, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
import openpyxl

logger = logging.getLogger(__name__)


class PDFConversionService:
    """Service for converting documents to PDF format."""

    def convert_to_pdf(
        self,
        input_path: str,
        output_path: str,
        file_type: str
    ) -> str:
        """
        Convert DOCX or XLSX to PDF.

        Args:
            input_path: Path to input file
            output_path: Path for output PDF
            file_type: Type of file (docx, xlsx)

        Returns:
            Path to generated PDF file

        Raises:
            ValueError: If file type not supported
            Exception: If conversion fails
        """
        if file_type == 'docx':
            return self.convert_docx_to_pdf(input_path, output_path)
        elif file_type == 'xlsx':
            return self.convert_xlsx_to_pdf(input_path, output_path)
        else:
            raise ValueError(f"Unsupported file type for PDF conversion: {file_type}")

    def convert_docx_to_pdf(self, input_path: str, output_path: str) -> str:
        """
        Convert DOCX to PDF using docx2pdf (Windows only).

        Args:
            input_path: Path to DOCX file
            output_path: Path for output PDF

        Returns:
            Path to generated PDF file

        Raises:
            ImportError: If docx2pdf not available (non-Windows)
            Exception: If conversion fails
        """
        try:
            # Import docx2pdf - only works on Windows with MS Word installed
            from docx2pdf import convert

            logger.info(f"Converting DOCX to PDF: {input_path} -> {output_path}")

            # Convert DOCX to PDF
            convert(input_path, output_path)

            if not os.path.exists(output_path):
                raise Exception("PDF conversion failed - output file not created")

            logger.info(f"DOCX to PDF conversion successful: {output_path}")
            return output_path

        except ImportError as e:
            logger.error("docx2pdf not available - requires Windows with MS Word")
            raise ImportError(
                "docx2pdf requires Windows with Microsoft Word installed. "
                "Consider using LibreOffice/unoconv for cross-platform support."
            ) from e
        except Exception as e:
            logger.error(f"DOCX to PDF conversion failed: {e}")
            raise Exception(f"Failed to convert DOCX to PDF: {e}") from e

    def convert_xlsx_to_pdf(self, input_path: str, output_path: str) -> str:
        """
        Convert XLSX to PDF using reportlab.
        Each sheet is converted to a separate page.

        Args:
            input_path: Path to XLSX file
            output_path: Path for output PDF

        Returns:
            Path to generated PDF file

        Raises:
            Exception: If conversion fails
        """
        try:
            logger.info(f"Converting XLSX to PDF: {input_path} -> {output_path}")

            # Load workbook
            workbook = openpyxl.load_workbook(input_path, data_only=True)

            # Create PDF document
            doc = SimpleDocTemplate(
                output_path,
                pagesize=A4,
                rightMargin=0.5*inch,
                leftMargin=0.5*inch,
                topMargin=0.5*inch,
                bottomMargin=0.5*inch
            )

            # Container for PDF elements
            elements = []
            styles = getSampleStyleSheet()

            # Process each sheet
            for sheet_idx, sheet_name in enumerate(workbook.sheetnames):
                sheet = workbook[sheet_name]

                # Add sheet title
                if sheet_idx > 0:
                    elements.append(PageBreak())

                sheet_title = Paragraph(
                    f"<b>Sheet: {sheet_name}</b>",
                    styles['Heading1']
                )
                elements.append(sheet_title)

                # Get sheet data
                data = []
                for row in sheet.iter_rows(values_only=True):
                    # Convert None to empty string and all values to strings
                    row_data = [str(cell) if cell is not None else '' for cell in row]
                    data.append(row_data)

                if not data:
                    # Empty sheet
                    elements.append(Paragraph("(Empty sheet)", styles['Normal']))
                    continue

                # Calculate column widths based on content
                max_cols = max(len(row) for row in data) if data else 0
                if max_cols == 0:
                    continue

                # Use fixed column width that fits the page
                available_width = doc.width
                col_width = available_width / max_cols if max_cols > 0 else 1*inch

                # Ensure all rows have same number of columns
                for row in data:
                    while len(row) < max_cols:
                        row.append('')

                # Create table
                table = Table(data, colWidths=[col_width] * max_cols)

                # Add table styling
                table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                    ('FONTSIZE', (0, 0), (-1, 0), 10),
                    ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                    ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                    ('GRID', (0, 0), (-1, -1), 1, colors.black),
                    ('FONTSIZE', (0, 1), (-1, -1), 8),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ]))

                elements.append(table)

            # Build PDF
            doc.build(elements)

            if not os.path.exists(output_path):
                raise Exception("PDF conversion failed - output file not created")

            logger.info(f"XLSX to PDF conversion successful: {output_path} ({len(workbook.sheetnames)} sheets)")
            return output_path

        except Exception as e:
            logger.error(f"XLSX to PDF conversion failed: {e}")
            raise Exception(f"Failed to convert XLSX to PDF: {e}") from e


# Singleton instance
pdf_conversion_service = PDFConversionService()
