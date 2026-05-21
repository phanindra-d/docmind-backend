# Message model - Individual messages in a chat (user questions + AI responses)

from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.models.database import Base


class Message(Base):
    """
    Individual message in chat conversation.

    Two types:
    - role="user": User's question
    - role="assistant": AI's answer (with citations)

    Example conversation:
    1. Message(role="user", content="What is ML?")
    2. Message(role="assistant", content="ML is...", citations=[...])
    3. Message(role="user", content="Give me examples")
    4. Message(role="assistant", content="Examples: ...", citations=[...])
    """
    __tablename__ = "messages"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Link to chat
    chat_id = Column(
        UUID(as_uuid=True),
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Message role
    role = Column(String(20), nullable=False)  # "user" or "assistant"

    # Message content
    content = Column(Text, nullable=False)

    # Citations (for assistant messages only)
    # Format: [{"chunk_id": "uuid", "page": 1, "score": 0.92, "text": "..."}]
    citations = Column(JSONB, nullable=True)

    # Token usage (for cost tracking)
    prompt_tokens = Column(Integer, nullable=True)
    completion_tokens = Column(Integer, nullable=True)

    # Timestamp
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    chat = relationship("Chat", back_populates="messages")

    def __repr__(self):
        preview = self.content[:50] + "..." if len(self.content) > 50 else self.content
        return f"<Message(id={self.id}, role={self.role}, content='{preview}')>"

    def to_dict(self):
        """Convert to dictionary for API responses."""
        return {
            "id": str(self.id),
            "chat_id": str(self.chat_id),
            "role": self.role,
            "content": self.content,
            "citations": self.citations,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens
        }
