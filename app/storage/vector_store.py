# Vector Store Service - Pinecone integration for similarity search

from pinecone import Pinecone
from typing import List, Dict, Optional
import os
from dotenv import load_dotenv

load_dotenv()


class VectorStoreService:
    """
    Pinecone vector database client.

    Handles:
    - Storing chunk embeddings
    - Similarity search (find relevant chunks for query)
    - Metadata filtering (by document, chat, user)

    Architecture:
    - Pinecone: Embeddings (1536 dims) + lightweight metadata
    - Postgres: Full text + extended metadata
    - Link: vector_id in Postgres → ID in Pinecone

    Performance:
    - Search: <100ms for millions of vectors
    - Upsert: <2s for 100 vectors
    - Algorithm: HNSW (Approximate Nearest Neighbors, 99%+ recall)
    """

    def __init__(
        self,
        index_name: str = "docmind-embeddings"
    ):
        """
        Initialize Pinecone client.

        Args:
            index_name: Name of Pinecone index (default: docmind-embeddings)
        """
        self.pc = Pinecone(api_key=os.getenv("PINECONE_API_KEY"))
        self.index_name = index_name
        self.index = self.pc.Index(index_name)

    def upsert_chunks(self, chunks: List[Dict]) -> Dict:
        """
        Store chunk embeddings in Pinecone.

        Args:
            chunks: List of chunk dicts with structure:
                {
                    "id": str (UUID),
                    "embedding": List[float] (1536 dims),
                    "metadata": {
                        "document_id": str (UUID),
                        "chunk_index": int,
                        "page_num": int (optional),
                        "section": str (optional),
                        "token_count": int
                    }
                }

        Returns:
            Dict with upsert statistics:
                {"upserted_count": int}

        Example:
            chunks = [
                {
                    "id": "chunk-uuid-1",
                    "embedding": [0.1, 0.2, ...],  # 1536 values
                    "metadata": {
                        "document_id": "doc-uuid",
                        "chunk_index": 0,
                        "page_num": 1,
                        "section": "Introduction",
                        "token_count": 450
                    }
                },
                ...
            ]
            result = service.upsert_chunks(chunks)
        """
        if not chunks:
            return {"upserted_count": 0}

        # Convert to Pinecone format
        vectors = []
        for chunk in chunks:
            # Validate required fields
            if "id" not in chunk or "embedding" not in chunk:
                raise ValueError("Each chunk must have 'id' and 'embedding' fields")

            # Build vector
            vector = {
                "id": str(chunk["id"]),
                "values": chunk["embedding"],
                "metadata": chunk.get("metadata", {})
            }

            # Clean metadata (Pinecone limits)
            # - Max 40KB per vector
            # - Only basic types (str, int, float, bool, list)
            metadata = vector["metadata"]
            cleaned_metadata = {
                "document_id": str(metadata.get("document_id", "")),
                "chunk_index": int(metadata.get("chunk_index", 0)),
                "token_count": int(metadata.get("token_count", 0))
            }

            # Optional fields
            if metadata.get("page_num"):
                cleaned_metadata["page_num"] = int(metadata["page_num"])
            if metadata.get("section"):
                cleaned_metadata["section"] = str(metadata["section"])[:255]  # Truncate

            vector["metadata"] = cleaned_metadata
            vectors.append(vector)

        # Upsert to Pinecone (batch operation)
        self.index.upsert(vectors=vectors)

        return {"upserted_count": len(vectors)}

    def search(
        self,
        query_embedding: List[float],
        top_k: int = 5,
        filter_dict: Optional[Dict] = None
    ) -> List[Dict]:
        """
        Search for similar chunks using vector similarity.

        Args:
            query_embedding: Query vector (1536 dims)
            top_k: Number of results to return (default: 5)
            filter_dict: Metadata filters (optional)
                Examples:
                - {"document_id": "doc-uuid"}  # Search within specific document
                - {"page_num": {"$gte": 10}}   # Page >= 10

        Returns:
            List of matches:
                [
                    {
                        "id": str (chunk ID),
                        "score": float (similarity score, 0-1),
                        "metadata": dict
                    },
                    ...
                ]

        Example:
            # Search across all documents
            results = service.search(query_embedding, top_k=5)

            # Search within specific document
            results = service.search(
                query_embedding,
                top_k=5,
                filter_dict={"document_id": "doc-uuid"}
            )
        """
        # Validate embedding (384 for all-MiniLM-L6-v2, 768 for all-mpnet-base-v2)
        expected_dim = 384  # Default for all-MiniLM-L6-v2
        if len(query_embedding) not in [384, 768, 1536]:
            raise ValueError(
                f"Query embedding dimension {len(query_embedding)} not supported. "
                f"Expected: 384 (all-MiniLM-L6-v2), 768 (all-mpnet-base-v2), or 1536 (OpenAI)"
            )

        # Query Pinecone
        response = self.index.query(
            vector=query_embedding,
            top_k=top_k,
            filter=filter_dict,
            include_metadata=True
        )

        # Convert to standard format
        results = []
        for match in response.matches:
            results.append({
                "id": match.id,
                "score": match.score,
                "metadata": match.metadata
            })

        return results

    def delete_by_document(self, document_id: str) -> Dict:
        """
        Delete all chunks for a document.

        Args:
            document_id: Document UUID

        Returns:
            Dict with deletion stats

        Note: Deletes by metadata filter (may take a few seconds)
        """
        self.index.delete(filter={"document_id": document_id})
        return {"status": "deleted", "document_id": document_id}

    def delete_chunks(self, chunk_ids: List[str]) -> Dict:
        """
        Delete specific chunks by ID.

        Args:
            chunk_ids: List of chunk IDs to delete

        Returns:
            Dict with deletion stats
        """
        if not chunk_ids:
            return {"deleted_count": 0}

        self.index.delete(ids=chunk_ids)
        return {"deleted_count": len(chunk_ids)}

    def get_stats(self) -> Dict:
        """
        Get index statistics.

        Returns:
            Dict with:
                - total_vector_count: Total vectors in index
                - dimension: Vector dimension
                - index_fullness: Index utilization (0-1)
        """
        stats = self.index.describe_index_stats()

        return {
            "total_vector_count": stats.total_vector_count,
            "dimension": stats.dimension,
            "index_fullness": stats.index_fullness,
            "namespaces": stats.namespaces
        }
