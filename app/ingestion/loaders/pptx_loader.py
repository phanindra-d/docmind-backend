# PPTX Loader - PowerPoint presentations

from pptx import Presentation
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
from app.core.exceptions import PDFLoadError


class PPTXLoadError(PDFLoadError):
    """Base exception for PPTX loading errors."""
    pass


class EmptyPPTXError(PPTXLoadError):
    """Raised when PPTX file has no content."""
    def __init__(self):
        super().__init__("PPTX file is empty")


class CorruptPPTXError(PPTXLoadError):
    """Raised when PPTX file is corrupted."""
    def __init__(self):
        super().__init__("PPTX file is corrupted or invalid")


class PPTXLoader:
    """
    Production-grade PPTX loader using python-pptx.

    Features:
    - Extract text from slides
    - Extract text from slide notes
    - Extract tables from slides (convert to markdown)
    - Preserve slide structure
    - Handle shapes and text boxes
    - Extract metadata (title, author, slide count)
    """

    def __init__(self, max_file_size_mb: int = 100):
        """
        Initialize PPTX loader.

        Args:
            max_file_size_mb: Maximum file size in MB (default: 100MB)
        """
        self.max_file_size = max_file_size_mb * 1024 * 1024

    def load(self, file_path: str) -> Dict:
        """
        Load PPTX file and extract content.

        Args:
            file_path: Path to PPTX file

        Returns:
            Dictionary containing:
            {
                "text": str,              # Full text content
                "pages": List[str],       # Text per slide
                "metadata": {
                    "file_name": str,
                    "file_size": int,
                    "slide_count": int,
                    "title": str,
                    "author": str,
                    ...
                }
            }

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file exceeds size limit
            EmptyPPTXError: If PPTX has no slides
            CorruptPPTXError: If PPTX cannot be parsed
        """
        # Validate file
        self._validate_file(file_path)

        # Load presentation
        try:
            prs = Presentation(file_path)
        except Exception as e:
            raise CorruptPPTXError()

        # Check if empty
        if len(prs.slides) == 0:
            raise EmptyPPTXError()

        # Extract text from all slides
        slides_text = []
        full_text_parts = []

        for slide_num, slide in enumerate(prs.slides, start=1):
            slide_text = self._extract_slide_text(slide, slide_num)
            slides_text.append(slide_text)
            full_text_parts.append(slide_text)

        # Combine all text
        full_text = "\n\n".join(full_text_parts)

        # Extract metadata
        metadata = self._extract_metadata(file_path, prs)

        return {
            "text": full_text,
            "pages": slides_text,  # Each slide = one "page"
            "metadata": metadata
        }

    def _validate_file(self, file_path: str) -> None:
        """
        Validate PPTX file before processing.

        Args:
            file_path: Path to file

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file is too large
        """
        path = Path(file_path)

        # Check exists
        if not path.exists():
            raise FileNotFoundError(f"PPTX file not found: {file_path}")

        # Check size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            from app.core.exceptions import FileTooLargeError
            raise FileTooLargeError(file_size, self.max_file_size)

    def _extract_slide_text(self, slide, slide_num: int) -> str:
        """
        Extract all text from a single slide.

        Args:
            slide: PowerPoint slide object
            slide_num: Slide number

        Returns:
            Formatted text from slide
        """
        text_parts = [f"[Slide {slide_num}]"]

        # Extract text from all shapes
        for shape in slide.shapes:
            # Text in text boxes and shapes
            if hasattr(shape, "text") and shape.text.strip():
                text_parts.append(shape.text.strip())

            # Tables
            if shape.has_table:
                table_text = self._extract_table_as_markdown(shape.table)
                text_parts.append(table_text)

        # Extract notes (if any)
        if slide.has_notes_slide:
            notes_text = slide.notes_slide.notes_text_frame.text.strip()
            if notes_text:
                text_parts.append(f"\n[Notes]\n{notes_text}")

        return "\n\n".join(text_parts)

    def _extract_table_as_markdown(self, table) -> str:
        """
        Extract table from slide and convert to markdown.

        Args:
            table: PowerPoint table object

        Returns:
            Markdown formatted table
        """
        lines = []

        # Extract all rows
        rows = []
        for row in table.rows:
            row_data = []
            for cell in row.cells:
                cell_text = cell.text.strip()
                row_data.append(cell_text)
            rows.append(row_data)

        if not rows:
            return ""

        # First row as header
        header = "| " + " | ".join(rows[0]) + " |"
        lines.append(header)

        # Separator
        separator = "| " + " | ".join("---" for _ in rows[0]) + " |"
        lines.append(separator)

        # Data rows
        for row in rows[1:]:
            row_line = "| " + " | ".join(row) + " |"
            lines.append(row_line)

        return "[Table]\n" + "\n".join(lines)

    def _extract_metadata(self, file_path: str, prs: Presentation) -> Dict:
        """
        Extract PPTX metadata.

        Args:
            file_path: Path to file
            prs: Presentation object

        Returns:
            Metadata dictionary
        """
        path = Path(file_path)

        # Core properties
        core_props = prs.core_properties

        # Extract title (from first slide if not in properties)
        title = core_props.title or self._extract_title_from_first_slide(prs)

        # Count elements
        slide_count = len(prs.slides)

        # Count tables across all slides
        table_count = 0
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_table:
                    table_count += 1

        return {
            # File info
            "file_name": path.name,
            "file_size": path.stat().st_size,
            "file_type": "presentation",

            # Presentation info
            "slide_count": slide_count,
            "title": title,
            "author": core_props.author or "Unknown",
            "subject": core_props.subject or None,
            "created": core_props.created.isoformat() if core_props.created else None,
            "modified": core_props.modified.isoformat() if core_props.modified else None,

            # Content stats
            "table_count": table_count,

            # For consistency with other loaders
            "page_count": slide_count,
            "is_searchable": True,
        }

    def _extract_title_from_first_slide(self, prs: Presentation) -> str:
        """
        Extract title from first slide if not in metadata.

        Args:
            prs: Presentation object

        Returns:
            Title string or "Untitled"
        """
        if len(prs.slides) == 0:
            return "Untitled"

        first_slide = prs.slides[0]

        # Try to find title placeholder
        for shape in first_slide.shapes:
            if hasattr(shape, "text") and shape.text.strip():
                # First text is likely the title
                return shape.text.strip()

        return "Untitled"
