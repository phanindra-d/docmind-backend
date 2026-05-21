# Chunk model - stores document chunks with full text

from sqlalchemy import Column, String, Integer, Text, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.models.database import Base


class Chunk(Base):
    """
    Document chunk with full text content.

    Hybrid storage strategy:
    - Postgres: Full text + metadata (this table)
    - Pinecone: Embeddings + core metadata (vector_id references Pinecone)

    Why both:
    - Pinecone: Fast vector similarity search (<100ms)
    - Postgres: Full text retrieval, keyword search, debugging

    Workflow:
    1. Document chunked → Chunk rows created
    2. Embeddings generated → Stored in Pinecone
    3. vector_id saved here (links Postgres ↔ Pinecone)
    4. Query: Search Pinecone → Get chunk IDs → Fetch text from Postgres
    """
    __tablename__ = "chunks"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Foreign key to document
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Chunk metadata
    chunk_index = Column(Integer, nullable=False)  # Position in document (0, 1, 2...)

    # Content (full text)
    content = Column(Text, nullable=False)

    # Deduplication hash (SHA-256)
    hash = Column(String(64), nullable=False, index=True)

    # Section/heading (detected during chunking)
    section = Column(String(255), nullable=True)

    # Page number (for PDFs, PPTX)
    page_num = Column(Integer, nullable=True)

    # Token count (for this chunk)
    token_count = Column(Integer, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Vector store reference
    # ID in Pinecone (format: "{document_id}_chunk_{chunk_index}")
    vector_id = Column(String(255), nullable=True, index=True)

    # Relationships
    document = relationship("Document", back_populates="chunks")

    def __repr__(self):
        return f"<Chunk(id={self.id}, doc_id={self.document_id}, index={self.chunk_index})>"

    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            "id": str(self.id),
            "document_id": str(self.document_id),
            "chunk_index": self.chunk_index,
            "content": self.content,
            "hash": self.hash,
            "section": self.section,
            "page_num": self.page_num,
            "token_count": self.token_count,
            "vector_id": self.vector_id,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }
