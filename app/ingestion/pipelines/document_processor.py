# Document Processor - End-to-end pipeline orchestrator

from typing import Dict
from pathlib import Path
from datetime import datetime
from sqlalchemy.orm import Session
import uuid

# Layer 1: Document ingestion
from app.ingestion.loaders import LoaderFactory
from app.ingestion.splitters import TextSplitterService

# Layer 2: Embeddings + vector storage
from app.ingestion.embeddings import EmbeddingService
from app.storage import VectorStoreService

# Database models
from app.models import Document, Chunk
from app.models.document import DocumentStatus


class DocumentProcessor:
    """
    Orchestrates complete document processing pipeline.

    Pipeline stages:
    1. Load document (Layer 1: LoaderFactory)
    2. Split into chunks (Layer 1: TextSplitterService)
    3. Save document + chunks to Postgres
    4. Generate embeddings (Layer 2: EmbeddingService)
    5. Store in Pinecone (Layer 2: VectorStoreService)
    6. Update document status → READY

    Error handling:
    - Rollback on failure (database transaction)
    - Update status to ERROR
    - Log error message

    Performance:
    - Batch embeddings (100 chunks per API call)
    - Batch Pinecone upsert
    - Target: <10s for 30-page PDF
    """

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 100
    ):
        """
        Initialize processor with services.

        Args:
            chunk_size: Tokens per chunk (default: 500)
            chunk_overlap: Overlap between chunks (default: 100)
        """
        # Layer 1 services
        self.text_splitter = TextSplitterService(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )

        # Layer 2 services
        self.embedding_service = EmbeddingService()
        self.vector_store = VectorStoreService()

    async def process_document(
        self,
        file_path: str,
        file_name: str,
        file_type: str,
        file_size: int,
        user_id: str,
        db: Session
    ) -> Dict:
        """
        Process document through complete pipeline.

        Args:
            file_path: Path to uploaded file
            file_name: Original filename
            file_type: File extension (.pdf, .docx, etc.)
            file_size: File size in bytes
            user_id: UUID of user who owns this document
            db: Database session

        Returns:
            Dict with processing results:
                {
                    "document_id": str,
                    "status": str,
                    "chunk_count": int,
                    "error": str (if failed)
                }
        """
        document_id = uuid.uuid4()

        try:
            # Create document record (status: UPLOADING)
            document = Document(
                id=document_id,
                file_name=file_name,
                file_type=file_type,
                file_size=file_size,
                user_id=user_id,
                status=DocumentStatus.UPLOADING
            )
            db.add(document)
            db.commit()

            # Update status: PROCESSING
            document.status = DocumentStatus.PROCESSING
            db.commit()

            # ============================================
            # STAGE 1: Extract text (Layer 1)
            # ============================================
            print(f"[{document_id}] Stage 1: Extracting text...")
            extraction_result = LoaderFactory.load(file_path)

            # Save metadata
            document.doc_metadata = extraction_result["metadata"]
            db.commit()

            # ============================================
            # STAGE 2: Split into chunks (Layer 1)
            # ============================================
            print(f"[{document_id}] Stage 2: Chunking text...")
            chunks_data = self.text_splitter.split_document(
                text=extraction_result["text"],
                metadata={
                    "document_id": str(document_id),
                    "doc_type": file_type.lstrip('.'),
                    "source_file": file_name
                }
            )

            if not chunks_data:
                raise Exception("No chunks generated (empty document)")

            print(f"[{document_id}] Generated {len(chunks_data)} chunks")

            # ============================================
            # STAGE 3: Save chunks to Postgres
            # ============================================
            print(f"[{document_id}] Stage 3: Saving chunks to database...")
            chunk_records = []

            for chunk_data in chunks_data:
                chunk = Chunk(
                    id=uuid.uuid4(),
                    document_id=document_id,
                    chunk_index=chunk_data["metadata"]["chunk_index"],
                    content=chunk_data["content"],
                    hash=chunk_data["hash"],
                    section=chunk_data["metadata"].get("section", ""),
                    page_num=chunk_data["metadata"].get("page_num"),
                    token_count=chunk_data["token_count"]
                )
                chunk_records.append(chunk)
                db.add(chunk)

            # Update document chunk count
            document.chunk_count = len(chunk_records)
            db.commit()

            # ============================================
            # STAGE 4: Generate embeddings (Layer 2)
            # ============================================
            print(f"[{document_id}] Stage 4: Generating embeddings...")

            # Extract chunk texts
            chunk_texts = [chunk_data["content"] for chunk_data in chunks_data]

            try:
                # Batch generate embeddings
                embeddings = self.embedding_service.generate_batch_embeddings(chunk_texts)
                print(f"[{document_id}] Generated {len(embeddings)} embeddings")

            except Exception as e:
                error_msg = str(e)
                # Check if quota/billing issue
                if "quota" in error_msg.lower() or "insufficient" in error_msg.lower():
                    print(f"[{document_id}] WARNING: OpenAI quota exceeded, skipping embeddings")
                    # Still mark as READY (can add embeddings later)
                    document.status = DocumentStatus.READY
                    document.processed_at = datetime.utcnow()
                    document.error_message = "Embeddings skipped due to API quota"
                    db.commit()

                    return {
                        "document_id": str(document_id),
                        "status": "ready",
                        "chunk_count": len(chunk_records),
                        "warning": "Embeddings not generated (API quota exceeded)"
                    }
                else:
                    raise  # Re-raise other errors

            # ============================================
            # STAGE 5: Store in Pinecone (Layer 2)
            # ============================================
            print(f"[{document_id}] Stage 5: Storing in vector database...")

            # Prepare vectors for Pinecone
            pinecone_chunks = []
            for i, (chunk_record, embedding) in enumerate(zip(chunk_records, embeddings)):
                pinecone_chunk = {
                    "id": str(chunk_record.id),
                    "embedding": embedding,
                    "metadata": {
                        "document_id": str(document_id),
                        "chunk_index": i,
                        "page_num": chunk_record.page_num,
                        "section": chunk_record.section,
                        "token_count": chunk_record.token_count
                    }
                }
                pinecone_chunks.append(pinecone_chunk)

                # Save vector_id in Postgres
                chunk_record.vector_id = str(chunk_record.id)

            # Upsert to Pinecone
            upsert_result = self.vector_store.upsert_chunks(pinecone_chunks)
            print(f"[{document_id}] Upserted {upsert_result['upserted_count']} vectors")

            # ============================================
            # STAGE 6: Mark as READY
            # ============================================
            document.status = DocumentStatus.READY
            document.processed_at = datetime.utcnow()
            db.commit()

            print(f"[{document_id}] Processing complete!")

            return {
                "document_id": str(document_id),
                "status": "ready",
                "chunk_count": len(chunk_records),
                "embeddings_generated": len(embeddings)
            }

        except Exception as e:
            # Rollback database changes
            db.rollback()

            # Update document status to ERROR
            try:
                document.status = DocumentStatus.ERROR
                document.error_message = str(e)
                db.commit()
            except:
                pass  # If even this fails, give up

            print(f"[{document_id}] ERROR: {str(e)}")

            return {
                "document_id": str(document_id),
                "status": "error",
                "error": str(e)
            }

    def get_document_status(self, document_id: str, db: Session) -> Dict:
        """
        Get document processing status.

        Args:
            document_id: Document UUID
            db: Database session

        Returns:
            Document status dict
        """
        document = db.query(Document).filter(Document.id == document_id).first()

        if not document:
            return {"error": "Document not found"}

        return document.to_dict()
