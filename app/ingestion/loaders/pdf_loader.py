# Production PDF Loader using PyMuPDF

import fitz  # PyMuPDF
from pathlib import Path
from typing import Dict, List, Tuple
from app.core.exceptions import (
    PDFLoadError,
    PasswordProtectedError,
    CorruptPDFError,
    FileTooLargeError,
    InvalidPDFError,
    EmptyPDFError
)


class PDFLoader:
    """
    Production-grade PDF loader using PyMuPDF (fitz).

    Features:
    - Fast text extraction
    - Metadata extraction
    - Searchable PDF detection
    - Error handling for corrupt/protected PDFs
    - Memory efficient page-by-page processing
    """

    def __init__(self, max_file_size_mb: int = 100):
        """
        Initialize PDF loader.

        Args:
            max_file_size_mb: Maximum allowed file size in MB (default: 100MB)
        """
        self.max_file_size = max_file_size_mb * 1024 * 1024  # Convert to bytes

    def load(self, file_path: str) -> Dict:
        """
        Load PDF and extract text + metadata.

        Args:
            file_path: Path to PDF file

        Returns:
            Dictionary containing:
            {
                "text": str,              # Full text content
                "pages": List[str],       # Text per page
                "metadata": {
                    "page_count": int,
                    "author": str,
                    "title": str,
                    "file_name": str,
                    "file_size": int,
                    "is_searchable": bool,
                    ...
                }
            }

        Raises:
            FileNotFoundError: If PDF file doesn't exist
            FileTooLargeError: If PDF exceeds size limit
            InvalidPDFError: If file is not a valid PDF
            PasswordProtectedError: If PDF is encrypted
            CorruptPDFError: If PDF is damaged
            EmptyPDFError: If PDF has no extractable text
        """
        # Validate file
        self._validate_file(file_path)

        # Open and process PDF
        try:
            doc = fitz.open(file_path)
        except RuntimeError as e:
            error_msg = str(e).lower()
            if "password" in error_msg or "encrypted" in error_msg:
                raise PasswordProtectedError()
            elif "damaged" in error_msg or "invalid" in error_msg:
                raise CorruptPDFError()
            else:
                raise PDFLoadError(f"Failed to open PDF: {str(e)}")

        try:
            # Extract text and metadata
            full_text, page_texts = self._extract_text(doc)
            metadata = self._extract_metadata(doc, file_path)

            # Check if PDF is searchable
            is_searchable = self._is_searchable(doc)
            metadata["is_searchable"] = is_searchable

            # Validate extracted content
            if not full_text.strip():
                if not is_searchable:
                    raise EmptyPDFError()

            return {
                "text": full_text,
                "pages": page_texts,
                "metadata": metadata
            }

        finally:
            doc.close()  # Always close document

    def _validate_file(self, file_path: str) -> None:
        """
        Validate PDF file before processing.

        Args:
            file_path: Path to PDF file

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file is too large
            InvalidPDFError: If file is not a PDF
        """
        path = Path(file_path)

        # Check if file exists
        if not path.exists():
            raise FileNotFoundError(f"PDF not found: {file_path}")

        # Check file size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            raise FileTooLargeError(file_size, self.max_file_size)

        # Check if it's a PDF (magic number check)
        with open(file_path, 'rb') as f:
            header = f.read(5)
            if not header.startswith(b'%PDF'):
                raise InvalidPDFError()

    def _extract_text(self, doc: fitz.Document) -> Tuple[str, List[str]]:
        """
        Extract text from all pages.

        Args:
            doc: PyMuPDF document object

        Returns:
            Tuple of (full_text, page_texts)
        """
        full_text_parts = []
        page_texts = []

        for page_num in range(len(doc)):
            page = doc[page_num]

            # Extract text with layout preservation
            text = page.get_text("text")

            # Clean text
            text = text.strip()

            # Store page text
            page_texts.append(text)
            full_text_parts.append(text)

        # Join all pages with double newline
        full_text = "\n\n".join(full_text_parts)

        return full_text, page_texts

    def _extract_metadata(self, doc: fitz.Document, file_path: str) -> Dict:
        """
        Extract PDF metadata.

        Args:
            doc: PyMuPDF document object
            file_path: Original file path

        Returns:
            Dictionary containing metadata
        """
        # Get PDF metadata
        meta = doc.metadata

        # Get file info
        file_info = Path(file_path)

        return {
            # Document info
            "page_count": doc.page_count,
            "author": meta.get("author", ""),
            "title": meta.get("title", ""),
            "subject": meta.get("subject", ""),
            "creator": meta.get("creator", ""),
            "producer": meta.get("producer", ""),
            "creation_date": meta.get("creationDate", ""),
            "modification_date": meta.get("modDate", ""),
            "is_encrypted": doc.is_encrypted,

            # File info
            "file_name": file_info.name,
            "file_size": file_info.stat().st_size,
        }

    def _is_searchable(self, doc: fitz.Document) -> bool:
        """
        Detect if PDF contains searchable text or is scanned.

        Strategy: Sample first few pages and check text density.

        Args:
            doc: PyMuPDF document object

        Returns:
            True if PDF is searchable, False if likely scanned
        """
        # Sample first 3 pages (or fewer if document is short)
        sample_size = min(3, doc.page_count)

        total_text_length = 0

        for page_num in range(sample_size):
            page = doc[page_num]
            text = page.get_text()
            total_text_length += len(text.strip())

        # Calculate average text per page
        avg_text_per_page = total_text_length / sample_size

        # Threshold: if less than 100 chars per page on average, likely scanned
        # This is a heuristic - adjust based on your PDFs
        return avg_text_per_page > 100

    def get_page_count(self, file_path: str) -> int:
        """
        Get page count without full text extraction (fast).

        Args:
            file_path: Path to PDF file

        Returns:
            Number of pages
        """
        self._validate_file(file_path)

        try:
            doc = fitz.open(file_path)
            page_count = doc.page_count
            doc.close()
            return page_count
        except Exception as e:
            raise PDFLoadError(f"Failed to get page count: {str(e)}")
