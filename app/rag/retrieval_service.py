# Retrieval Service - Find relevant chunks for user query

from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from app.ingestion.embeddings import EmbeddingService
from app.storage import VectorStoreService
from app.models import Chunk


class RetrievalService:
    """
    Retrieves relevant document chunks for user query.

    Pipeline:
    1. User query → Embedding
    2. Search Pinecone (vector similarity)
    3. Fetch full text from Postgres
    4. Return ranked chunks with scores

    Example:
        service = RetrievalService()
        chunks = await service.retrieve(
            query="What is machine learning?",
            document_id="doc-uuid",
            top_k=5
        )
        # Returns: [
        #   {"content": "ML is...", "score": 0.92, "page": 1},
        #   {"content": "Algorithms...", "score": 0.87, "page": 2},
        #   ...
        # ]
    """

    def __init__(self):
        """Initialize embedding and vector store services."""
        self.embedding_service = EmbeddingService()
        self.vector_store = VectorStoreService()

    async def retrieve_relevant_chunks(
        self,
        query: str,
        db: Session,
        document_id: Optional[str] = None,
        top_k: int = 5
    ) -> List[Dict]:
        """
        Retrieve relevant chunks for query.

        Args:
            query: User question
            db: Database session
            document_id: Optional - filter by specific document
            top_k: Number of chunks to return (default: 5)

        Returns:
            List of chunks with metadata:
            [
                {
                    "id": "chunk-uuid",
                    "content": "Full chunk text...",
                    "score": 0.92,
                    "document_id": "doc-uuid",
                    "page_num": 1,
                    "section": "Introduction",
                    "token_count": 487
                },
                ...
            ]
        """
        # Step 1: Generate query embedding
        query_embedding = self.embedding_service.generate_embedding(query)

        # Step 2: Search Pinecone for similar vectors
        filter_dict = None
        if document_id:
            filter_dict = {"document_id": document_id}

        search_results = self.vector_store.search(
            query_embedding=query_embedding,
            top_k=top_k,
            filter_dict=filter_dict
        )

        # Step 3: Fetch full text from Postgres
        chunk_ids = [result["id"] for result in search_results]

        if not chunk_ids:
            return []

        # Query Postgres for chunk content
        chunks = db.query(Chunk).filter(Chunk.id.in_(chunk_ids)).all()

        # Create lookup for scores
        score_map = {result["id"]: result["score"] for result in search_results}

        # Step 4: Combine Postgres data + Pinecone scores
        enriched_chunks = []
        for chunk in chunks:
            chunk_id = str(chunk.id)
            enriched_chunks.append({
                "id": chunk_id,
                "content": chunk.content,
                "score": score_map.get(chunk_id, 0.0),
                "document_id": str(chunk.document_id),
                "page_num": chunk.page_num,
                "section": chunk.section,
                "token_count": chunk.token_count,
                "chunk_index": chunk.chunk_index
            })

        # Sort by score (highest first)
        enriched_chunks.sort(key=lambda x: x["score"], reverse=True)

        return enriched_chunks

    def get_retrieval_stats(self, chunks: List[Dict]) -> Dict:
        """
        Get statistics about retrieval results.

        Args:
            chunks: Retrieved chunks

        Returns:
            Stats dict with averages and totals
        """
        if not chunks:
            return {
                "total_chunks": 0,
                "avg_score": 0.0,
                "total_tokens": 0,
                "unique_pages": 0
            }

        scores = [c["score"] for c in chunks]
        tokens = [c["token_count"] for c in chunks]
        pages = set(c["page_num"] for c in chunks if c["page_num"] is not None)

        return {
            "total_chunks": len(chunks),
            "avg_score": sum(scores) / len(scores),
            "max_score": max(scores),
            "min_score": min(scores),
            "total_tokens": sum(tokens),
            "unique_pages": len(pages)
        }
