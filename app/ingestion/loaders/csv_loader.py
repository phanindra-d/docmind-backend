# CSV Loader - Structured data files

import pandas as pd
import chardet
from pathlib import Path
from typing import Dict, List, Optional
from app.core.exceptions import PDFLoadError


class CSVLoadError(PDFLoadError):
    """Base exception for CSV loading errors."""
    pass


class EmptyCSVError(CSVLoadError):
    """Raised when CSV file is empty."""
    def __init__(self):
        super().__init__("CSV file is empty")


class MalformedCSVError(CSVLoadError):
    """Raised when CSV file is malformed."""
    def __init__(self, details: str = ""):
        msg = "CSV file is malformed"
        if details:
            msg += f": {details}"
        super().__init__(msg)


class CSVLoader:
    """
    Production-grade CSV loader using pandas.

    Features:
    - Auto-detect delimiter (comma, semicolon, tab, pipe)
    - Handle large CSVs (chunked processing)
    - Convert to markdown table format
    - Preserve data types
    - Handle edge cases (quotes, newlines in cells)
    - Memory efficient
    """

    # Common delimiters to try
    COMMON_DELIMITERS = [',', ';', '\t', '|']

    def __init__(self, max_file_size_mb: int = 100, max_preview_rows: int = 1000):
        """
        Initialize CSV loader.

        Args:
            max_file_size_mb: Maximum file size in MB (default: 100MB)
            max_preview_rows: Max rows to include in preview (default: 1000)
        """
        self.max_file_size = max_file_size_mb * 1024 * 1024
        self.max_preview_rows = max_preview_rows

    def load(self, file_path: str) -> Dict:
        """
        Load CSV file and extract content.

        Args:
            file_path: Path to CSV file

        Returns:
            Dictionary containing:
            {
                "text": str,              # CSV as markdown table
                "pages": List[str],       # Chunks of rows
                "metadata": {
                    "file_name": str,
                    "file_size": int,
                    "row_count": int,
                    "column_count": int,
                    "columns": List[str],
                    "delimiter": str,
                    ...
                }
            }

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file exceeds size limit
            EmptyCSVError: If CSV is empty
            MalformedCSVError: If CSV cannot be parsed
        """
        # Validate file
        self._validate_file(file_path)

        # Detect encoding FIRST (prevents UTF-8 errors on Windows-encoded CSVs)
        encoding = self._detect_encoding(file_path)

        # Detect delimiter using detected encoding
        delimiter = self._detect_delimiter(file_path, encoding)

        # Read CSV (full DataFrame - needed for RAG)
        try:
            df = pd.read_csv(
                file_path,
                delimiter=delimiter,
                encoding=encoding,
                on_bad_lines='skip',  # Skip bad lines instead of failing
                engine='python'  # More flexible parser
            )
        except Exception as e:
            error_msg = str(e)
            if "empty" in error_msg.lower():
                raise EmptyCSVError()
            else:
                raise MalformedCSVError(str(e))

        # Validate DataFrame
        if df.empty:
            raise EmptyCSVError()

        # Convert to markdown table
        markdown_text = self._dataframe_to_markdown(df)

        # Create text chunks (for large CSVs)
        chunks = self._create_chunks(df, chunk_size=100)

        # Extract metadata
        metadata = self._extract_metadata(file_path, df, delimiter)

        return {
            "text": markdown_text,
            "pages": chunks,  # Chunks of rows
            "metadata": metadata
        }

    def _validate_file(self, file_path: str) -> None:
        """
        Validate CSV file before processing.

        Args:
            file_path: Path to file

        Raises:
            FileNotFoundError: If file doesn't exist
            FileTooLargeError: If file is too large
        """
        path = Path(file_path)

        # Check exists
        if not path.exists():
            raise FileNotFoundError(f"CSV file not found: {file_path}")

        # Check size
        file_size = path.stat().st_size
        if file_size > self.max_file_size:
            from app.core.exceptions import FileTooLargeError
            raise FileTooLargeError(file_size, self.max_file_size)

    def _detect_encoding(self, file_path: str) -> str:
        """
        Auto-detect file encoding.

        Args:
            file_path: Path to CSV file

        Returns:
            Detected encoding string
        """
        with open(file_path, 'rb') as f:
            raw_data = f.read(10240)  # 10KB sample

        result = chardet.detect(raw_data)

        if result['encoding'] and result.get('confidence', 0) > 0.7:
            return result['encoding'].lower()

        return 'utf-8'

    def _detect_delimiter(self, file_path: str, encoding: str = 'utf-8') -> str:
        """
        Auto-detect CSV delimiter.

        Reads first few lines and tries common delimiters.

        Args:
            file_path: Path to CSV file
            encoding: File encoding to use

        Returns:
            Detected delimiter character
        """
        # Read first few lines with detected encoding
        with open(file_path, 'r', encoding=encoding, errors='replace') as f:
            sample_lines = [f.readline() for _ in range(5)]

        sample = ''.join(sample_lines)

        # Count occurrences of each delimiter
        delimiter_counts = {}
        for delim in self.COMMON_DELIMITERS:
            count = sample.count(delim)
            delimiter_counts[delim] = count

        # Return most common
        if delimiter_counts:
            detected = max(delimiter_counts, key=delimiter_counts.get)
            # If detected delimiter appears at least once per line on average
            if delimiter_counts[detected] >= len(sample_lines):
                return detected

        # Default to comma
        return ','

    def _dataframe_to_markdown(self, df: pd.DataFrame, max_rows: Optional[int] = None) -> str:
        """
        Convert DataFrame to markdown table format.

        Args:
            df: Pandas DataFrame
            max_rows: Maximum rows to include (None = all)

        Returns:
            Markdown formatted table
        """
        # Use smaller preview for performance (500 rows max)
        if max_rows is None:
            max_rows = min(500, self.max_preview_rows)

        # Limit rows
        if len(df) > max_rows:
            df_preview = df.head(max_rows)
            truncated = True
        else:
            df_preview = df
            truncated = False

        # Always use fast markdown (no width calculation for speed)
        markdown = self._fast_markdown(df_preview)

        # Add truncation notice
        if truncated:
            markdown += f"\n\n... ({len(df) - max_rows} more rows)"

        return markdown

    def _fast_markdown(self, df: pd.DataFrame) -> str:
        """
        Fast markdown generation (no column width calculation).

        Args:
            df: Pandas DataFrame

        Returns:
            Markdown table string
        """
        lines = []

        # Header
        header = "| " + " | ".join(str(col) for col in df.columns) + " |"
        lines.append(header)

        # Separator (simple dashes, no alignment)
        separator = "| " + " | ".join("---" for _ in df.columns) + " |"
        lines.append(separator)

        # Rows
        for _, row in df.iterrows():
            row_line = "| " + " | ".join(str(val) for val in row) + " |"
            lines.append(row_line)

        return "\n".join(lines)

    def _manual_markdown(self, df: pd.DataFrame) -> str:
        """
        Manually create markdown table (fallback if tabulate not available).

        Args:
            df: Pandas DataFrame

        Returns:
            Markdown table string
        """
        # Convert to string
        df_str = df.astype(str)

        # Get column widths
        col_widths = {}
        for col in df_str.columns:
            max_width = max(
                len(str(col)),
                df_str[col].str.len().max() if len(df_str) > 0 else 0
            )
            col_widths[col] = max_width

        lines = []

        # Header
        header = "| " + " | ".join(
            str(col).ljust(col_widths[col]) for col in df_str.columns
        ) + " |"
        lines.append(header)

        # Separator
        separator = "| " + " | ".join(
            "-" * col_widths[col] for col in df_str.columns
        ) + " |"
        lines.append(separator)

        # Rows
        for _, row in df_str.iterrows():
            row_line = "| " + " | ".join(
                str(row[col]).ljust(col_widths[col]) for col in df_str.columns
            ) + " |"
            lines.append(row_line)

        return "\n".join(lines)

    def _create_chunks(self, df: pd.DataFrame, chunk_size: int = 100) -> List[str]:
        """
        Create text chunks from DataFrame (for large CSVs).

        Args:
            df: Pandas DataFrame
            chunk_size: Rows per chunk

        Returns:
            List of markdown table chunks
        """
        chunks = []

        # If small enough, return as single chunk
        if len(df) <= self.max_preview_rows:
            return [self._dataframe_to_markdown(df)]

        # Split into chunks
        for start_idx in range(0, len(df), chunk_size):
            end_idx = min(start_idx + chunk_size, len(df))
            chunk_df = df.iloc[start_idx:end_idx]

            chunk_text = f"Rows {start_idx + 1}-{end_idx}:\n"
            chunk_text += self._dataframe_to_markdown(chunk_df)

            chunks.append(chunk_text)

            # Limit total chunks
            if len(chunks) >= 10:  # Max 10 chunks
                remaining = len(df) - end_idx
                if remaining > 0:
                    chunks.append(f"... ({remaining} more rows not shown)")
                break

        return chunks

    def _extract_metadata(self, file_path: str, df: pd.DataFrame, delimiter: str) -> Dict:
        """
        Extract CSV metadata.

        Args:
            file_path: Path to file
            df: Pandas DataFrame
            delimiter: Detected delimiter

        Returns:
            Metadata dictionary
        """
        path = Path(file_path)

        # Get column info
        columns = df.columns.tolist()
        dtypes = df.dtypes.apply(str).to_dict()

        # Statistics
        numeric_cols = df.select_dtypes(include=['number']).columns.tolist()

        return {
            # File info
            "file_name": path.name,
            "file_size": path.stat().st_size,
            "file_type": "spreadsheet",

            # Data info
            "row_count": len(df),
            "column_count": len(df.columns),
            "columns": columns,
            "delimiter": delimiter,
            "data_types": dtypes,
            "numeric_columns": numeric_cols,

            # For consistency
            "page_count": max(1, (len(df) // 100) + 1),  # Estimate "pages"
            "is_searchable": True,
        }

    def get_summary_stats(self, file_path: str) -> Dict:
        """
        Get summary statistics without full load (fast for large CSVs).

        Args:
            file_path: Path to CSV file

        Returns:
            Summary statistics
        """
        self._validate_file(file_path)

        encoding = self._detect_encoding(file_path)
        delimiter = self._detect_delimiter(file_path, encoding)

        # Read only first few rows
        df_sample = pd.read_csv(
            file_path,
            delimiter=delimiter,
            nrows=10,
            encoding=encoding
        )

        # Count total rows (fast)
        with open(file_path, 'r') as f:
            row_count = sum(1 for _ in f) - 1  # Subtract header

        return {
            "row_count": row_count,
            "column_count": len(df_sample.columns),
            "columns": df_sample.columns.tolist(),
            "delimiter": delimiter,
            "sample_rows": df_sample.head(5).to_dict('records')
        }

    def get_column_info(self, file_path: str) -> List[Dict]:
        """
        Get detailed column information.

        Args:
            file_path: Path to CSV file

        Returns:
            List of column info dictionaries
        """
        encoding = self._detect_encoding(file_path)
        delimiter = self._detect_delimiter(file_path, encoding)

        df = pd.read_csv(file_path, delimiter=delimiter, encoding=encoding)

        column_info = []

        for col in df.columns:
            info = {
                "name": col,
                "type": str(df[col].dtype),
                "null_count": int(df[col].isnull().sum()),
                "unique_count": int(df[col].nunique()),
            }

            # Add stats for numeric columns
            if pd.api.types.is_numeric_dtype(df[col]):
                info.update({
                    "min": float(df[col].min()),
                    "max": float(df[col].max()),
                    "mean": float(df[col].mean()),
                })

            column_info.append(info)

        return column_info
