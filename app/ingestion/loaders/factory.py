# Document Loader Factory - Auto-routes to correct loader based on file type

from pathlib import Path
from typing import Dict, Type, Optional


class UnsupportedFileTypeError(Exception):
    """Raised when file type is not supported."""
    def __init__(self, file_ext: str, supported: list):
        self.file_ext = file_ext
        self.supported = supported
        super().__init__(
            f"File type '{file_ext}' not supported. "
            f"Supported types: {', '.join(supported)}"
        )


class LoaderFactory:
    """
    Factory for creating document loaders based on file type.

    Automatically detects file extension and routes to appropriate loader.
    Uses dictionary dispatch for O(1) lookup (instant routing).

    Usage:
        # Auto-detect and load
        result = LoaderFactory.load("document.pdf")

        # Check support
        if LoaderFactory.supports(".docx"):
            loader = LoaderFactory.get_loader("document.docx")
    """

    # Import loaders (add as you implement them)
    from app.ingestion.loaders.pdf_loader import PDFLoader
    from app.ingestion.loaders.txt_loader import TXTLoader
    from app.ingestion.loaders.docx_loader import DOCXLoader
    from app.ingestion.loaders.csv_loader import CSVLoader
    from app.ingestion.loaders.pptx_loader import PPTXLoader

    # Loader registry - maps file extension to loader class
    _loaders: Dict[str, Type] = {
        ".pdf": PDFLoader,
        ".txt": TXTLoader,
        ".docx": DOCXLoader,
        ".doc": DOCXLoader,  # Same loader handles both
        ".csv": CSVLoader,
        ".pptx": PPTXLoader,
        ".ppt": PPTXLoader,  # Same loader handles both
    }

    @classmethod
    def get_loader(cls, file_path: str):
        """
        Get appropriate loader instance for file type.

        Args:
            file_path: Path to file

        Returns:
            Loader instance (PDFLoader, DOCXLoader, etc.)

        Raises:
            UnsupportedFileTypeError: If file type not supported
        """
        # Extract file extension
        ext = Path(file_path).suffix.lower()

        # Lookup loader class
        loader_class = cls._loaders.get(ext)

        if not loader_class:
            raise UnsupportedFileTypeError(ext, cls.supported_extensions())

        # Return new loader instance
        return loader_class()

    @classmethod
    def load(cls, file_path: str) -> dict:
        """
        Convenience method - auto-select loader and load file.

        This is the main entry point for loading documents.

        Args:
            file_path: Path to document file

        Returns:
            Dictionary with structure:
            {
                "text": str,              # Full text content
                "pages": List[str],       # Text per page/section
                "metadata": {
                    "page_count": int,
                    "file_name": str,
                    "file_type": str,
                    "file_size": int,
                    ...
                }
            }

        Raises:
            UnsupportedFileTypeError: If file type not supported
            Various loader-specific errors (PDFLoadError, etc.)
        """
        loader = cls.get_loader(file_path)
        return loader.load(file_path)

    @classmethod
    def supports(cls, file_ext: str) -> bool:
        """
        Check if file extension is supported.

        Args:
            file_ext: Extension with or without dot (.pdf or pdf)

        Returns:
            True if supported, False otherwise
        """
        # Normalize extension
        if not file_ext.startswith("."):
            file_ext = f".{file_ext}"

        return file_ext.lower() in cls._loaders

    @classmethod
    def supported_extensions(cls) -> list:
        """
        Get list of all supported file extensions.

        Returns:
            List of extensions (e.g., ['.pdf', '.docx', '.txt'])
        """
        return sorted(cls._loaders.keys())

    @classmethod
    def register_loader(cls, extension: str, loader_class: Type):
        """
        Register a new loader (useful for plugins/extensions).

        Args:
            extension: File extension (with or without dot)
            loader_class: Loader class to use
        """
        if not extension.startswith("."):
            extension = f".{extension}"

        cls._loaders[extension.lower()] = loader_class

    @classmethod
    def get_file_type(cls, file_path: str) -> Optional[str]:
        """
        Get file type/category.

        Args:
            file_path: Path to file

        Returns:
            File type string or None if unsupported
        """
        ext = Path(file_path).suffix.lower()

        # Map extensions to categories
        if ext in [".pdf"]:
            return "pdf"
        elif ext in [".docx", ".doc"]:
            return "word"
        elif ext in [".txt"]:
            return "text"
        elif ext in [".csv"]:
            return "spreadsheet"
        elif ext in [".pptx", ".ppt"]:
            return "presentation"
        else:
            return None
