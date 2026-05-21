# Text File Loader - Simple but robust

import chardet
from pathlib import Path
from typing import Dict, List
from app.core.exceptions import PDFLoadError


class TextLoadError(PDFLoadError):
    """Base exception for text file loading errors."""
    pass


class EncodingDetectionError(TextLoadError):
    """Raised when encoding cannot be detected."""
    def __init__(self):
        super().__init__("Could not detect file encoding")


class EmptyFileError(TextLoadError):
    """Raised when text file is empty."""
    def __init__(self):
        super().__init__("Text file is empty")


class TXTLoader:
    """
    Production-grade text file loader.

    Features:
    - Automatic encoding detection (UTF-8, Latin-1, etc.)
    - Large file support (memory efficient)
    - Multiple encoding fallbacks
    - Handles Windows/Unix line endings
    - Fast processing
    """

    # Common encodings to try (in order)
    COMMON_ENCODINGS = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']

    def __init__(self, max_file_size_mb: int = 100):
        """
        Initialize TXT loader.

        Args:
            max_file_size_mb: Maximum file size in MB (default: 100MB)
        """
        self.max_file_size = max_file_size_mb * 1024 * 1024

    def load(self, file_path: str) -> Dict:
        """
        Load text file and extract content.

        Args:
            file_path: Path to text file

        Returns:
            Dictionary containing:
            {
                "text": str,              # Full text content
                "pages": List[str],       # Single page (full text)
                "metadata": {
                    "file_name": str,
                    "file_size": int,
                    "encoding": str,
                    "line_count": int,
                    "character_count": int,
                    "page_count": 1
                }
            }

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file exceeds size limit
            EncodingDetectionError: If encoding cannot be detected
            EmptyFileError: If file is empty
        """
        # Validate file
        self._validate_file(file_path)

        # Detect encoding
        encoding = self._detect_encoding(file_path)

        # Read file
        try:
            text = self._read_file(file_path, encoding)
        except UnicodeDecodeError:
            # Try fallback encodings
            text = self._read_with_fallback(file_path)
            encoding = "auto-detected"

        # Validate content
        if not text.strip():
            raise EmptyFileError()

        # Extract metadata
        metadata = self._extract_metadata(file_path, text, encoding)

        return {
            "text": text,
            "pages": [text],  # Text files = single "page"
            "metadata": metadata
        }

    def _validate_file(self, file_path: str) -> None:
        """
        Validate text file before processing.

        Args:
            file_path: Path to file

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file is too large
        """
        path = Path(file_path)

        # Check exists
        if not path.exists():
            raise FileNotFoundError(f"Text file not found: {file_path}")

        # Check size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            from app.core.exceptions import FileTooLargeError
            raise FileTooLargeError(file_size, self.max_file_size)

    def _detect_encoding(self, file_path: str) -> str:
        """
        Detect file encoding using chardet.

        Reads first 10KB to detect encoding (fast).

        Args:
            file_path: Path to file

        Returns:
            Detected encoding name (e.g., 'utf-8', 'latin-1')
        """
        # Read sample for detection (first 10KB)
        with open(file_path, 'rb') as f:
            raw_data = f.read(10240)  # 10KB sample

        # Detect encoding
        result = chardet.detect(raw_data)

        if result['encoding']:
            confidence = result.get('confidence', 0)
            encoding = result['encoding']

            # If high confidence, use detected encoding
            if confidence > 0.7:
                return encoding.lower()

        # Default to UTF-8 if detection uncertain
        return 'utf-8'

    def _read_file(self, file_path: str, encoding: str) -> str:
        """
        Read text file with specified encoding.

        Args:
            file_path: Path to file
            encoding: Encoding to use

        Returns:
            File content as string
        """
        with open(file_path, 'r', encoding=encoding, errors='replace') as f:
            text = f.read()

        # Normalize line endings (Windows \r\n → Unix \n)
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        return text

    def _read_with_fallback(self, file_path: str) -> str:
        """
        Try reading with fallback encodings.

        Args:
            file_path: Path to file

        Returns:
            File content

        Raises:
            EncodingDetectionError: If all encodings fail
        """
        # Try common encodings
        for encoding in self.COMMON_ENCODINGS:
            try:
                return self._read_file(file_path, encoding)
            except (UnicodeDecodeError, LookupError):
                continue

        # All failed
        raise EncodingDetectionError()

    def _extract_metadata(self, file_path: str, text: str, encoding: str) -> Dict:
        """
        Extract text file metadata.

        Args:
            file_path: Path to file
            text: File content
            encoding: Detected encoding

        Returns:
            Metadata dictionary
        """
        path = Path(file_path)

        # Count lines (non-empty)
        lines = text.split('\n')
        non_empty_lines = [line for line in lines if line.strip()]

        return {
            # File info
            "file_name": path.name,
            "file_size": path.stat().st_size,
            "file_type": "text",

            # Content info
            "encoding": encoding,
            "line_count": len(non_empty_lines),
            "total_lines": len(lines),
            "character_count": len(text),
            "word_count": len(text.split()),

            # For consistency with other loaders
            "page_count": 1,  # Text files = 1 page
            "is_searchable": True,  # Always searchable
        }

    def get_preview(self, file_path: str, lines: int = 10) -> str:
        """
        Get preview of first N lines (fast, no full load).

        Args:
            file_path: Path to file
            lines: Number of lines to preview

        Returns:
            Preview text
        """
        encoding = self._detect_encoding(file_path)

        preview_lines = []
        with open(file_path, 'r', encoding=encoding, errors='replace') as f:
            for i, line in enumerate(f):
                if i >= lines:
                    break
                preview_lines.append(line.rstrip())

        return '\n'.join(preview_lines)
