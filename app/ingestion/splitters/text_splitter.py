# Text Splitter Service - Semantic chunking for RAG

from langchain_text_splitters import RecursiveCharacterTextSplitter
import tiktoken
import hashlib
from typing import List, Dict, Optional


class TextSplitterService:
    """
    Production text splitting with deduplication and metadata.

    Features:
    - Semantic chunking (500 tokens, 100 overlap by default)
    - Section detection (simple heuristic)
    - SHA-256 deduplication
    - Rich metadata attachment
    - Token counting with tiktoken
    """

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 100,
        model_name: str = "gpt-3.5-turbo"
    ):
        """
        Initialize text splitter.

        Args:
            chunk_size: Target chunk size in tokens (default: 500)
            chunk_overlap: Overlap between chunks in tokens (default: 100)
            model_name: Model for token counting (default: gpt-3.5-turbo)
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        # Tiktoken for accurate token counting
        try:
            self.encoding = tiktoken.encoding_for_model(model_name)
        except KeyError:
            # Fallback to cl100k_base (GPT-3.5/GPT-4 encoding)
            self.encoding = tiktoken.get_encoding("cl100k_base")

        # LangChain RecursiveCharacterTextSplitter
        # Splits on semantic boundaries: \n\n → \n → . → space
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=self._count_tokens,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

    def split_document(
        self,
        text: str,
        metadata: Dict
    ) -> List[Dict]:
        """
        Split document into chunks with metadata.

        Args:
            text: Full document text (from any loader)
            metadata: Base metadata dict with:
                - doc_id: UUID string
                - doc_type: File type (pdf, word, spreadsheet, etc.)
                - source_file: Original filename
                - page_num: Optional page number

        Returns:
            List of chunks:
            [
                {
                    "content": str,
                    "metadata": {
                        "doc_id": str,
                        "chunk_index": int,
                        "doc_type": str,
                        "source_file": str,
                        "section": str,
                        "token_count": int,
                        "page_num": int (optional)
                    },
                    "hash": str,
                    "token_count": int
                },
                ...
            ]
        """
        # Validate input
        if not text or not text.strip():
            return []

        # Split text into chunks
        chunk_texts = self.splitter.split_text(text)

        # Enrich each chunk with metadata
        enriched_chunks = []
        seen_hashes = set()

        for idx, chunk_text in enumerate(chunk_texts):
            # Detect section/heading
            section = self._detect_section(chunk_text)

            # Calculate hash for deduplication
            chunk_hash = self._hash_chunk(chunk_text)

            # Skip exact duplicates
            if chunk_hash in seen_hashes:
                continue
            seen_hashes.add(chunk_hash)

            # Count tokens
            token_count = self._count_tokens(chunk_text)

            # Build enriched chunk
            enriched_chunks.append({
                "content": chunk_text,
                "metadata": {
                    **metadata,  # Include base metadata (doc_id, doc_type, etc.)
                    "chunk_index": idx,
                    "section": section,
                    "token_count": token_count
                },
                "hash": chunk_hash,
                "token_count": token_count
            })

        return enriched_chunks

    def _count_tokens(self, text: str) -> int:
        """
        Count tokens using tiktoken.

        Args:
            text: Text to count

        Returns:
            Token count
        """
        return len(self.encoding.encode(text))

    def _hash_chunk(self, text: str) -> str:
        """
        Generate SHA-256 hash of normalized content for deduplication.

        Normalization:
        - Lowercase
        - Strip leading/trailing whitespace

        Args:
            text: Chunk text

        Returns:
            Hex SHA-256 hash
        """
        # Normalize: lowercase + strip whitespace
        normalized = text.lower().strip()

        # SHA-256 hash
        return hashlib.sha256(normalized.encode('utf-8')).hexdigest()

    def _detect_section(self, text: str) -> str:
        """
        Simple heuristic section/heading detection.

        Rules:
        - Lines in ALL CAPS (>3 chars) = headers
        - Lines ending with ':' (<100 chars) = section titles

        Args:
            text: Chunk text

        Returns:
            Section name or empty string
        """
        lines = text.split('\n')

        # Check first 3 lines for section markers
        for line in lines[:3]:
            line = line.strip()

            if not line:
                continue

            # ALL CAPS = header (e.g., "INTRODUCTION", "CHAPTER 1")
            if line.isupper() and len(line) > 3:
                return line

            # Ends with colon = section (e.g., "Background:", "Methods:")
            if line.endswith(':') and len(line) < 100:
                return line.rstrip(':')

        return ""

    def get_stats(self, chunks: List[Dict]) -> Dict:
        """
        Get statistics about chunks.

        Args:
            chunks: List of enriched chunks

        Returns:
            Stats dict with counts and averages
        """
        if not chunks:
            return {
                "total_chunks": 0,
                "total_tokens": 0,
                "avg_tokens_per_chunk": 0,
                "unique_sections": 0,
                "duplicates_removed": 0
            }

        total_tokens = sum(c['token_count'] for c in chunks)
        sections = set(c['metadata']['section'] for c in chunks if c['metadata']['section'])

        return {
            "total_chunks": len(chunks),
            "total_tokens": total_tokens,
            "avg_tokens_per_chunk": total_tokens / len(chunks),
            "unique_sections": len(sections),
            "sections": list(sections)
        }
