# RAG Service - Orchestrates retrieval + generation pipeline

from typing import Dict, Optional
from sqlalchemy.orm import Session

from app.rag.retrieval_service import RetrievalService
from app.rag.generation_agent import GenerationAgent


class RAGService:
    """
    Complete RAG (Retrieval-Augmented Generation) pipeline.

    Combines:
    1. Retrieval: Find relevant chunks
    2. Generation: Generate answer with LLM

    Example:
        rag = RAGService()
        result = await rag.query(
            query="What is machine learning?",
            document_id="doc-uuid",
            db=db_session
        )
        # Returns: {
        #     "answer": "ML is...",
        #     "citations": [...],
        #     "source_chunks": [...]
        # }
    """

    def __init__(
        self,
        retrieval_top_k: int = 5,
        llm_model: str = "llama-3.3-70b-versatile"
    ):
        """
        Initialize RAG services.

        Args:
            retrieval_top_k: Number of chunks to retrieve
            llm_model: Groq model for generation
        """
        self.retrieval = RetrievalService()
        self.generation = GenerationAgent(model=llm_model)
        self.retrieval_top_k = retrieval_top_k

    async def query(
        self,
        query: str,
        db: Session,
        document_id: Optional[str] = None,
        include_chunks: bool = True
    ) -> Dict:
        """
        Complete RAG query pipeline.

        Args:
            query: User question
            db: Database session
            document_id: Optional - filter by document
            include_chunks: Include full chunk data in response

        Returns:
            {
                "answer": str,
                "citations": List[Dict],
                "source_chunks": List[Dict],  # if include_chunks=True
                "retrieval_stats": Dict,
                "generation_stats": Dict
            }
        """
        # Step 1: Retrieve relevant chunks
        chunks = await self.retrieval.retrieve_relevant_chunks(
            query=query,
            db=db,
            document_id=document_id,
            top_k=self.retrieval_top_k
        )

        # Get retrieval stats
        retrieval_stats = self.retrieval.get_retrieval_stats(chunks)

        # Step 2: Generate answer
        generation_result = await self.generation.generate_answer(
            query=query,
            context_chunks=chunks
        )

        # Build response
        response = {
            "answer": generation_result["answer"],
            "citations": generation_result["citations"],
            "retrieval_stats": retrieval_stats,
            "generation_stats": {
                "prompt_tokens": generation_result["prompt_tokens"],
                "completion_tokens": generation_result["completion_tokens"],
                "model": generation_result["model"]
            }
        }

        # Include full chunks if requested
        if include_chunks:
            response["source_chunks"] = chunks

        return response

    async def query_streaming(
        self,
        query: str,
        db: Session,
        document_id: Optional[str] = None
    ):
        """
        Stream RAG response (for real-time UI updates).

        TODO: Implement streaming with Groq API
        Current version: Returns complete response

        Args:
            query: User question
            db: Database session
            document_id: Optional document filter

        Yields:
            Response chunks as they're generated
        """
        # For now, return complete response
        # Future: Stream from Groq for better UX
        result = await self.query(query, db, document_id, include_chunks=False)
        yield result

    def get_config(self) -> Dict:
        """Get RAG configuration."""
        model_info = self.generation.get_model_info()
        return {
            "retrieval_top_k": self.retrieval_top_k,
            "llm_model": model_info["model"],
            "temperature": model_info["temperature"],
            "max_tokens": model_info["max_tokens"],
            "agent_type": model_info.get("agent_type", "Direct LLM")
        }
