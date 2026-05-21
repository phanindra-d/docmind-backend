# Chat model - Conversation thread for a document

from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.models.database import Base


class Chat(Base):
    """
    Chat conversation thread.

    Links user questions/answers to specific document.
    One chat = one conversation about one document.

    Example:
    - User uploads research_paper.pdf
    - Creates chat for that document
    - Asks multiple questions in same chat
    - All Q&A stored as messages
    """
    __tablename__ = "chats"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Link to document (nullable - chat can exist without document initially)
    document_id = Column(
        UUID(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True,
        index=True
    )

    # Chat title (auto-generated from first question)
    title = Column(String(255), nullable=True)

    # User ownership (Layer 4)
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="chats")
    document = relationship("Document", backref="chats")
    messages = relationship("Message", back_populates="chat", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Chat(id={self.id}, document_id={self.document_id}, title='{self.title}')>"

    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            "id": str(self.id),
            "document_id": str(self.document_id) if self.document_id else None,
            "has_document": self.document_id is not None,
            "title": self.title,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "message_count": len(self.messages) if self.messages else 0
        }
