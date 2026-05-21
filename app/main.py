# DocMind AI Backend - FastAPI Application Entry Point

from fastapi import FastAPI, UploadFile, File, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel
from typing import Optional
from sqlalchemy.orm import Session
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
import tempfile
import os
import secrets
from pathlib import Path

# Layer 1 imports
from app.ingestion.loaders import LoaderFactory

# Layer 2 imports
from app.ingestion.pipelines import DocumentProcessor
from app.models import Base, engine, get_db, User, Document, Chat, Message, Chunk

# Layer 3 imports
from app.rag import RAGService

# Layer 4 imports (Authentication)
from app.routers import auth
from app.core.auth import get_current_user

# ============================================================================
# Request/Response Models
# ============================================================================

class CreateChatRequest(BaseModel):
    """Request body for creating a new chat."""
    document_id: Optional[str] = None
    title: Optional[str] = None

class QueryRequest(BaseModel):
    """Request body for querying a document."""
    query: str

# Initialize FastAPI app
app = FastAPI(
    title="DocMind AI Backend",
    description="AI-powered RAG chatbot backend for document Q&A",
    version="0.3.0",  # Updated to 0.3.0 (Layer 3 + CORS)
    docs_url="/docs",  # Swagger UI at /docs
    redoc_url="/redoc"   # ReDoc at /redoc
)

# Configure CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",      # React/Vue/Angular dev server
        "http://127.0.0.1:3000",      # Alternative localhost
    ],
    allow_credentials=True,
    allow_methods=["*"],              # Allow all methods (GET, POST, etc.)
    allow_headers=["*"],              # Allow all headers
)

# Configure session middleware (Layer 4 - Authentication)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET", secrets.token_urlsafe(32)),
    session_cookie="docmind_session",
    max_age=60 * 60 * 24 * 7,  # 7 days
    https_only=False  # Set True in production with HTTPS
)

# Configure rate limiting (per-IP)
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Initialize services
document_processor = DocumentProcessor()
rag_service = RAGService()

# Register routers
app.include_router(auth.router)


@app.on_event("startup")
def startup_event():
    """Create database tables on startup."""
    Base.metadata.create_all(bind=engine)
    print("Database tables created/verified")
    print("CORS enabled for: http://localhost:3000")


@app.get("/")
def read_root():
    """Root endpoint - health check."""
    return {
        "message": "DocMind AI Backend",
        "status": "running",
        "version": "0.1.0"
    }


@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "docmind-backend"
    }


# ============================================================================
# Layer 3: RAG Query & Chat Endpoints (v3 API)
# ============================================================================

@app.post("/api/v3/chats", tags=["RAG - Layer 3"])
def create_chat(
    request: CreateChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create new chat thread.

    **Requires authentication.**

    **Two modes:**
    1. Empty chat: No document_id → create chat, upload doc later
    2. With document: Include document_id → ready for queries

    Request body:
    ```json
    {
        "document_id": "uuid-optional",
        "title": "Optional title"
    }
    ```

    Returns:
        Chat object with ID
    """
    # If document_id provided, verify it exists, is ready, and belongs to user
    if request.document_id:
        document = db.query(Document).filter(
            Document.id == request.document_id,
            Document.user_id == current_user.id
        ).first()

        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        if document.status.value != "ready":
            raise HTTPException(
                status_code=400,
                detail=f"Document not ready. Status: {document.status.value}"
            )

        default_title = f"Chat about {document.file_name}"
    else:
        default_title = "New Chat"

    # Create chat (with or without document)
    chat = Chat(
        document_id=request.document_id,
        title=request.title or default_title,
        user_id=current_user.id
    )
    db.add(chat)
    db.commit()
    db.refresh(chat)

    return chat.to_dict()


@app.post("/api/v3/chats/{chat_id}/document", tags=["RAG - Layer 3"])
@limiter.limit("10/hour")
async def upload_document_to_chat(
    request: Request,
    chat_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Upload document to existing chat.

    **Requires authentication.**

    **Use case:** User created empty chat, now uploads document

    **Flow:**
    1. Verify chat exists and has no document yet
    2. Process document (extract → chunk → embed → store)
    3. Link document to chat
    4. Return document_id + processing stats
    """
    # Verify chat exists and belongs to user
    chat = db.query(Chat).filter(
        Chat.id == chat_id,
        Chat.user_id == current_user.id
    ).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    # Check if chat already has document
    if chat.document_id:
        raise HTTPException(
            status_code=400,
            detail="Chat already has a document. Create new chat for different document."
        )

    # Validate file type
    file_ext = Path(file.filename).suffix.lower()
    if not LoaderFactory.supports(file_ext):
        supported = LoaderFactory.supported_extensions()
        raise HTTPException(
            status_code=400,
            detail=f"File type '{file_ext}' not supported. Supported: {', '.join(supported)}"
        )

    # Save to temp file
    temp_dir = tempfile.gettempdir()
    temp_path = Path(temp_dir) / file.filename

    try:
        # Write file
        with open(temp_path, 'wb') as f:
            content = await file.read()
            f.write(content)

        file_size = temp_path.stat().st_size

        # Process document (use global document_processor)
        result = await document_processor.process_document(
            file_path=str(temp_path),
            file_name=file.filename,
            file_type=file_ext,
            file_size=file_size,
            user_id=str(current_user.id),
            db=db
        )

        document_id = result["document_id"]

        # Link document to chat
        chat.document_id = document_id
        chat.title = f"Chat about {file.filename}"
        db.commit()
        db.refresh(chat)

        # Get document stats
        document = db.query(Document).filter(Document.id == document_id).first()
        chunk_count = db.query(Chunk).filter(Chunk.document_id == document_id).count()

        return {
            "chat_id": str(chat.id),
            "document_id": str(document_id),
            "status": document.status.value,
            "chunk_count": chunk_count,
            "embeddings_generated": chunk_count,
            "file_name": file.filename
        }

    finally:
        # Cleanup
        if temp_path.exists():
            os.remove(temp_path)


@app.post("/api/v3/chats/{chat_id}/query", tags=["RAG - Layer 3"])
@limiter.limit("50/hour")
async def query_chat(
    request: Request,
    chat_id: str,
    body: QueryRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Ask question about document in chat.

    **Requires authentication.**

    **Complete RAG Pipeline:**
    1. Retrieve relevant chunks (vector search)
    2. Generate answer with LLM (Groq)
    3. Save question + answer as messages
    4. Return answer with citations

    Request body:
    ```json
    {
        "query": "Your question here"
    }
    ```

    Args:
        chat_id: Chat UUID
        query: User question

    Returns:
        {
            "message_id": str,
            "answer": str,
            "citations": List[Dict],
            "source_chunks": List[Dict],
            "stats": Dict
        }
    """
    # Verify chat exists and belongs to user
    chat = db.query(Chat).filter(
        Chat.id == chat_id,
        Chat.user_id == current_user.id
    ).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    # Check if chat has document
    if not chat.document_id:
        raise HTTPException(
            status_code=400,
            detail="Chat has no document yet. Upload a document first."
        )

    # Save user message
    user_message = Message(
        chat_id=chat_id,
        role="user",
        content=body.query
    )
    db.add(user_message)
    db.commit()

    # Run RAG pipeline
    try:
        result = await rag_service.query(
            query=body.query,
            db=db,
            document_id=str(chat.document_id),
            include_chunks=True
        )

        # Save assistant message
        assistant_message = Message(
            chat_id=chat_id,
            role="assistant",
            content=result["answer"],
            citations=result["citations"],
            prompt_tokens=result["generation_stats"]["prompt_tokens"],
            completion_tokens=result["generation_stats"]["completion_tokens"]
        )
        db.add(assistant_message)

        # Update chat title from first question if not set
        if not chat.title or chat.title.startswith("Chat about"):
            chat.title = body.query[:100] + ("..." if len(body.query) > 100 else "")

        db.commit()
        db.refresh(assistant_message)

        return {
            "message_id": str(assistant_message.id),
            "answer": result["answer"],
            "citations": result["citations"],
            "source_chunks": result["source_chunks"],
            "retrieval_stats": result["retrieval_stats"],
            "generation_stats": result["generation_stats"]
        }

    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


@app.get("/api/v3/chats/{chat_id}", tags=["RAG - Layer 3"])
def get_chat(
    chat_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get chat details.

    **Requires authentication.**

    Returns:
        Chat object with message count
    """
    chat = db.query(Chat).filter(
        Chat.id == chat_id,
        Chat.user_id == current_user.id
    ).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    return chat.to_dict()


@app.get("/api/v3/chats/{chat_id}/history", tags=["RAG - Layer 3"])
def get_chat_history(
    chat_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get full chat history (all messages).

    **Requires authentication.**

    Returns:
        List of messages (user questions + assistant answers)
        Ordered by timestamp (oldest first)
    """
    chat = db.query(Chat).filter(
        Chat.id == chat_id,
        Chat.user_id == current_user.id
    ).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    messages = db.query(Message).filter(
        Message.chat_id == chat_id
    ).order_by(Message.created_at).all()

    return {
        "chat_id": chat_id,
        "document_id": str(chat.document_id),
        "title": chat.title,
        "messages": [msg.to_dict() for msg in messages],
        "message_count": len(messages)
    }


@app.get("/api/v3/chats", tags=["RAG - Layer 3"])
def list_chats(
    document_id: str = None,
    skip: int = 0,
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all chats for current user.

    **Requires authentication.**

    Query params:
    - document_id: Filter by document (optional)
    - skip: Pagination offset
    - limit: Max results
    """
    query = db.query(Chat).filter(Chat.user_id == current_user.id)

    if document_id:
        query = query.filter(Chat.document_id == document_id)

    chats = query.order_by(Chat.created_at.desc()).offset(skip).limit(limit).all()

    return {
        "chats": [chat.to_dict() for chat in chats],
        "count": len(chats)
    }


@app.delete("/api/v3/chats/{chat_id}", tags=["RAG - Layer 3"])
def delete_chat(
    chat_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete chat and all associated messages.

    **Requires authentication.**

    **Note:** Document is NOT deleted (other chats may use it)
    Only deletes:
    - Chat record
    - All messages in that chat (CASCADE)

    Returns:
        Success status with deleted message count
    """
    # Find chat and verify ownership
    chat = db.query(Chat).filter(
        Chat.id == chat_id,
        Chat.user_id == current_user.id
    ).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    # Count messages before deletion
    message_count = len(chat.messages)

    # Delete (CASCADE will delete messages)
    db.delete(chat)
    db.commit()

    return {
        "success": True,
        "chat_id": chat_id,
        "deleted_messages": message_count
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
