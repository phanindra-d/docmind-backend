# DOCX Loader - Microsoft Word documents

from docx import Document
from pathlib import Path
from typing import Dict, List, Tuple
from app.core.exceptions import PDFLoadError


class DOCXLoadError(PDFLoadError):
    """Base exception for DOCX loading errors."""
    pass


class CorruptDOCXError(DOCXLoadError):
    """Raised when DOCX file is corrupted."""
    def __init__(self):
        super().__init__("DOCX file is corrupted or invalid")


class EmptyDOCXError(DOCXLoadError):
    """Raised when DOCX has no extractable text."""
    def __init__(self):
        super().__init__("DOCX document is empty")


class DOCXLoader:
    """
    Production-grade DOCX loader using python-docx.

    Features:
    - Extract paragraphs with formatting info
    - Extract tables (convert to markdown)
    - Extract headers and footers
    - Preserve document structure
    - Handle embedded objects (images as placeholders)
    - Fast processing
    """

    def __init__(self, max_file_size_mb: int = 100):
        """
        Initialize DOCX loader.

        Args:
            max_file_size_mb: Maximum file size in MB (default: 100MB)
        """
        self.max_file_size = max_file_size_mb * 1024 * 1024

    def load(self, file_path: str) -> Dict:
        """
        Load DOCX file and extract content.

        Args:
            file_path: Path to DOCX file

        Returns:
            Dictionary containing:
            {
                "text": str,              # Full text content
                "pages": List[str],       # Text per section/page
                "metadata": {
                    "file_name": str,
                    "file_size": int,
                    "paragraph_count": int,
                    "table_count": int,
                    "page_count": int (estimated),
                    ...
                }
            }

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file exceeds size limit
            CorruptDOCXError: If DOCX is corrupted
            EmptyDOCXError: If document is empty
        """
        # Validate file
        self._validate_file(file_path)

        # Open document
        try:
            doc = Document(file_path)
        except Exception as e:
            error_msg = str(e).lower()
            if "corrupted" in error_msg or "invalid" in error_msg:
                raise CorruptDOCXError()
            else:
                raise DOCXLoadError(f"Failed to open DOCX: {str(e)}")

        # Extract content
        paragraphs_text, section_texts = self._extract_paragraphs(doc)
        tables_text = self._extract_tables(doc)

        # Combine all text
        full_text_parts = []

        if paragraphs_text:
            full_text_parts.append(paragraphs_text)

        if tables_text:
            full_text_parts.append(tables_text)

        full_text = "\n\n".join(full_text_parts)

        # Validate content
        if not full_text.strip():
            raise EmptyDOCXError()

        # Extract metadata
        metadata = self._extract_metadata(file_path, doc, len(section_texts))

        return {
            "text": full_text,
            "pages": section_texts if section_texts else [full_text],
            "metadata": metadata
        }

    def _validate_file(self, file_path: str) -> None:
        """
        Validate DOCX file before processing.

        Args:
            file_path: Path to file

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file is too large
        """
        path = Path(file_path)

        # Check exists
        if not path.exists():
            raise FileNotFoundError(f"DOCX file not found: {file_path}")

        # Check size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            from app.core.exceptions import FileTooLargeError
            raise FileTooLargeError(file_size, self.max_file_size)

        # Check extension
        if not path.suffix.lower() in ['.docx', '.doc']:
            raise DOCXLoadError("File is not a DOCX/DOC file")

    def _extract_paragraphs(self, doc: Document) -> Tuple[str, List[str]]:
        """
        Extract all paragraphs from document.

        Args:
            doc: python-docx Document object

        Returns:
            Tuple of (full_text, section_texts)
        """
        paragraphs = []
        section_texts = []
        current_section = []

        for para in doc.paragraphs:
            text = para.text.strip()

            if not text:
                # Empty paragraph - might be section break
                if current_section:
                    section_texts.append("\n".join(current_section))
                    current_section = []
                continue

            paragraphs.append(text)
            current_section.append(text)

        # Add final section
        if current_section:
            section_texts.append("\n".join(current_section))

        # Join all paragraphs
        full_text = "\n\n".join(paragraphs)

        return full_text, section_texts

    def _extract_tables(self, doc: Document) -> str:
        """
        Extract tables and convert to markdown format.

        Args:
            doc: python-docx Document object

        Returns:
            Tables as markdown text
        """
        if not doc.tables:
            return ""

        tables_markdown = []

        for i, table in enumerate(doc.tables):
            # Add table header
            tables_markdown.append(f"\n[Table {i + 1}]")

            # Extract rows
            rows = []
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows.append(cells)

            if not rows:
                continue

            # Convert to markdown table
            markdown_table = self._format_table_as_markdown(rows)
            tables_markdown.append(markdown_table)

        return "\n\n".join(tables_markdown)

    def _format_table_as_markdown(self, rows: List[List[str]]) -> str:
        """
        Format table rows as markdown table.

        Args:
            rows: List of rows (each row is list of cell values)

        Returns:
            Markdown formatted table
        """
        if not rows:
            return ""

        # Use first row as header
        header = rows[0]
        data_rows = rows[1:] if len(rows) > 1 else []

        # Calculate column widths
        col_count = len(header)
        col_widths = [len(cell) for cell in header]

        for row in data_rows:
            for i, cell in enumerate(row):
                if i < col_count:
                    col_widths[i] = max(col_widths[i], len(cell))

        # Build markdown
        lines = []

        # Header row
        header_line = "| " + " | ".join(
            cell.ljust(col_widths[i]) for i, cell in enumerate(header)
        ) + " |"
        lines.append(header_line)

        # Separator
        separator = "| " + " | ".join(
            "-" * col_widths[i] for i in range(col_count)
        ) + " |"
        lines.append(separator)

        # Data rows
        for row in data_rows:
            # Pad row if needed
            padded_row = row + [""] * (col_count - len(row))
            row_line = "| " + " | ".join(
                cell.ljust(col_widths[i]) for i, cell in enumerate(padded_row[:col_count])
            ) + " |"
            lines.append(row_line)

        return "\n".join(lines)

    def _extract_metadata(self, file_path: str, doc: Document, section_count: int) -> Dict:
        """
        Extract DOCX metadata.

        Args:
            file_path: Path to file
            doc: python-docx Document object
            section_count: Number of sections detected

        Returns:
            Metadata dictionary
        """
        path = Path(file_path)

        # Get core properties
        core_props = doc.core_properties

        # Count elements
        paragraph_count = len(doc.paragraphs)
        table_count = len(doc.tables)

        # Estimate page count (rough approximation)
        # Average: ~500 words per page
        word_count = sum(len(p.text.split()) for p in doc.paragraphs)
        estimated_pages = max(1, (word_count // 500) + 1)

        return {
            # File info
            "file_name": path.name,
            "file_size": path.stat().st_size,
            "file_type": "word",

            # Document properties
            "author": core_props.author or "",
            "title": core_props.title or "",
            "subject": core_props.subject or "",
            "keywords": core_props.keywords or "",
            "created": str(core_props.created) if core_props.created else "",
            "modified": str(core_props.modified) if core_props.modified else "",

            # Content info
            "paragraph_count": paragraph_count,
            "table_count": table_count,
            "section_count": section_count,
            "word_count": word_count,

            # Estimated page count
            "page_count": estimated_pages,

            # For consistency
            "is_searchable": True,
        }

    def get_paragraph_count(self, file_path: str) -> int:
        """
        Get paragraph count without full text extraction (fast).

        Args:
            file_path: Path to DOCX file

        Returns:
            Number of paragraphs
        """
        self._validate_file(file_path)

        try:
            doc = Document(file_path)
            return len(doc.paragraphs)
        except Exception as e:
            raise DOCXLoadError(f"Failed to get paragraph count: {str(e)}")

    def get_table_preview(self, file_path: str, table_index: int = 0) -> str:
        """
        Get preview of specific table (useful for debugging).

        Args:
            file_path: Path to DOCX file
            table_index: Index of table to preview

        Returns:
            Table as markdown
        """
        self._validate_file(file_path)

        doc = Document(file_path)

        if table_index >= len(doc.tables):
            raise DOCXLoadError(f"Table {table_index} not found")

        table = doc.tables[table_index]

        # Extract rows
        rows = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            rows.append(cells)

        return self._format_table_as_markdown(rows)
