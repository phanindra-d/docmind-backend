# Document model - tracks uploaded documents and processing status

from sqlalchemy import Column, String, Integer, BigInteger, DateTime, Enum, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from app.models.database import Base


class DocumentStatus(str, enum.Enum):
    """Document processing status."""
    UPLOADING = "uploading"       # File upload in progress
    PROCESSING = "processing"     # Extracting + chunking + embedding
    READY = "ready"               # Fully processed, ready for queries
    ERROR = "error"               # Processing failed


class Document(Base):
    """
    Document metadata and processing status.

    Tracks uploaded documents through processing pipeline:
    1. Upload → UPLOADING
    2. Extract + chunk → PROCESSING
    3. Embed + store → PROCESSING
    4. Complete → READY

    Related:
    - Has many Chunks (1:many)
    - Belongs to Chat (many:1) - Layer 3
    """
    __tablename__ = "documents"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # User ownership (Layer 4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # File information
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(10), nullable=False)  # pdf, docx, txt, csv, pptx
    file_size = Column(BigInteger, nullable=False)  # Bytes
    file_path = Column(String(500), nullable=True)  # S3 path or local (Layer 4)

    # Processing status
    status = Column(
        Enum(DocumentStatus),
        nullable=False,
        default=DocumentStatus.UPLOADING
    )
    error_message = Column(Text, nullable=True)

    # Statistics
    chunk_count = Column(Integer, default=0)

    # Extended metadata (JSON)
    # Stores: page_count, author, title, sections, etc.
    # Note: Named 'doc_metadata' to avoid conflict with SQLAlchemy's reserved 'metadata'
    doc_metadata = Column(JSONB, nullable=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    processed_at = Column(DateTime, nullable=True)  # When processing completed

    # Relationships
    user = relationship("User", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Document(id={self.id}, file_name='{self.file_name}', status={self.status})>"

    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            "id": str(self.id),
            "file_name": self.file_name,
            "file_type": self.file_type,
            "file_size": self.file_size,
            "status": self.status.value,
            "chunk_count": self.chunk_count,
            "metadata": self.doc_metadata,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
            "error_message": self.error_message
        }
