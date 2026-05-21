# Generation Agent - ReAct agent for answer generation with citations

from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from typing import List, Dict
import os
import re

# Agent tools imported but not used yet - will be integrated when LangGraph agent is added
# from app.rag.agent_tools import extract_citations, validate_sources, format_final_answer


class GenerationAgent:
    """
    ReAct agent for answer generation with citation extraction.

    Agent workflow:
    1. Thought: Analyze question and context
    2. Action: Generate answer based on context
    3. Observation: Validate answer against sources
    4. Action: Extract citations from answer
    5. Action: Format final answer with citations
    6. Finish: Return formatted result

    Falls back to direct LLM call if agent fails.
    """

    def __init__(
        self,
        model: str = "llama-3.3-70b-versatile",
        temperature: float = 0.7,
        max_tokens: int = 1024
    ):
        """
        Initialize LangChain-based generation with Groq LLM.

        Args:
            model: Groq model name
            temperature: Response randomness (0=deterministic, 1=creative)
            max_tokens: Max response length
        """
        # LLM
        self.llm = ChatGroq(
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            api_key=os.getenv("GROQ_API_KEY")
        )

        # Store model config
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

        # Note: Full ReAct agent with tools to be added later using LangGraph
        # Currently using LangChain for prompt management and LLM orchestration
        self.agent_executor = None

        print(f"GenerationAgent initialized with LangChain + {model}")

    async def generate_answer(
        self,
        query: str,
        context_chunks: List[Dict]
    ) -> Dict:
        """
        Generate answer using ReAct agent or fallback to direct LLM.

        Args:
            query: User question
            context_chunks: Retrieved chunks from retrieval service

        Returns:
            {
                "answer": str,
                "citations": List[Dict],
                "prompt_tokens": int,
                "completion_tokens": int,
                "model": str,
                "agent_steps": List[Dict]  # NEW: agent reasoning trace (if agent used)
            }
        """
        if not context_chunks:
            return {
                "answer": "No relevant information found in the document to answer your question.",
                "citations": [],
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "model": self.model
            }

        # Build context string
        context = self._build_context(context_chunks)

        # Try agent first, fallback to direct LLM if agent fails or not available
        if self.agent_executor:
            try:
                result = await self._generate_with_agent(query, context, context_chunks)
                return result
            except Exception as e:
                print(f"Agent failed: {e}. Falling back to direct LLM.")
                return await self._fallback_generation(query, context_chunks)
        else:
            # No agent available - use direct LLM
            return await self._fallback_generation(query, context_chunks)

    async def _generate_with_agent(
        self,
        query: str,
        context: str,
        context_chunks: List[Dict]
    ) -> Dict:
        """
        Generate answer using ReAct agent.

        Args:
            query: User question
            context: Context string built from chunks
            context_chunks: Original chunks for tools

        Returns:
            Answer dict with agent reasoning steps
        """
        # Run agent
        result = await self.agent_executor.ainvoke({
            "context": context,
            "question": query,
            "chunks": context_chunks  # Pass to tools
        })

        # Parse agent output
        final_answer = result["output"]

        # Extract citations from answer (agent should have done this via tool)
        # Fallback if agent didn't use tool properly
        if isinstance(final_answer, dict) and "citations" in final_answer:
            citations = final_answer["citations"]
            answer_text = final_answer.get("answer", str(final_answer))
        else:
            answer_text = str(final_answer)
            citations = self._fallback_citation_extraction(answer_text, context_chunks)

        return {
            "answer": answer_text,
            "citations": citations,
            "prompt_tokens": 0,  # Groq doesn't expose token counts via LangChain yet
            "completion_tokens": 0,
            "model": self.model,
            "agent_steps": result.get("intermediate_steps", [])
        }

    async def _fallback_generation(
        self,
        query: str,
        context_chunks: List[Dict]
    ) -> Dict:
        """
        Direct LLM generation using LangChain.

        Args:
            query: User question
            context_chunks: Retrieved chunks

        Returns:
            Answer dict with citations
        """
        # Build prompt
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a helpful AI assistant that answers questions based on provided document context.

Guidelines:
- Answer ONLY based on the provided context
- Be concise and accurate
- If information is not in context, say so clearly
- Reference sources by page numbers when available (e.g., "According to page 5...", "As mentioned on page 12...")
- Do NOT use phrases like "Chunk 1", "Source 1", or "(no specific page number available)"
- If page number unavailable, just state the information naturally without citation format
- Maintain professional tone
- Don't make up information"""),
            ("user", """Context from document:
{context}

Question: {question}

Answer the question based ONLY on the context provided. If the context doesn't contain enough information, say so. Include specific references to which parts of the context support your answer.""")
        ])

        context = self._build_context(context_chunks)

        # Create chain and invoke
        chain = prompt | self.llm
        result = await chain.ainvoke({"context": context, "question": query})

        # Extract answer text from AIMessage
        answer = result.content if hasattr(result, 'content') else str(result)
        citations = self._fallback_citation_extraction(answer, context_chunks)

        return {
            "answer": answer,
            "citations": citations,
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "model": self.model
        }

    def _build_context(self, chunks: List[Dict]) -> str:
        """
        Build context string from chunks.

        Format:
        [Page 1]:
        {content}

        [Page 3, Section: Introduction]:
        {content}
        """
        context_parts = []

        for chunk in chunks:
            # Build source header
            if chunk.get('page_num'):
                header = f"[Page {chunk['page_num']}"
                if chunk.get('section'):
                    header += f", Section: {chunk['section']}"
                header += "]:"
            else:
                # No page number available
                if chunk.get('section'):
                    header = f"[Section: {chunk['section']}]:"
                else:
                    header = "[Document excerpt]:"

            context_parts.append(f"{header}\n{chunk['content']}")

        return "\n\n".join(context_parts)

    def _fallback_citation_extraction(
        self,
        answer: str,
        chunks: List[Dict]
    ) -> List[Dict]:
        """
        Fallback citation extraction if agent doesn't use tool.

        Looks for patterns like "page 5", "Page 12", etc.
        Returns chunks that were likely referenced.

        Args:
            answer: LLM response
            chunks: Retrieved chunks

        Returns:
            List of cited chunks with metadata
        """
        citations = []
        mentioned_pages = set()

        # Extract page mentions
        page_patterns = [
            r"[Pp]age\s+(\d+)",
            r"p\.\s*(\d+)",  # e.g., "p. 5"
        ]

        for pattern in page_patterns:
            matches = re.finditer(pattern, answer)
            for match in matches:
                try:
                    page_num = int(match.group(1))
                    mentioned_pages.add(page_num)
                except ValueError:
                    continue

        # Match mentioned pages to chunks
        if mentioned_pages:
            for chunk in chunks:
                if chunk.get("page_num") in mentioned_pages:
                    citations.append({
                        "chunk_id": chunk["id"],
                        "page_num": chunk["page_num"],
                        "section": chunk.get("section", ""),
                        "score": chunk.get("score", 0.0),
                        "preview": chunk["content"][:200] + "..." if len(chunk["content"]) > 200 else chunk["content"]
                    })
        else:
            # No mentions - return high-scoring chunks
            for chunk in chunks:
                if chunk.get("score", 0) > 0.8:
                    citations.append({
                        "chunk_id": chunk["id"],
                        "page_num": chunk.get("page_num"),
                        "section": chunk.get("section", ""),
                        "score": chunk.get("score", 0.0),
                        "preview": chunk["content"][:200] + "..." if len(chunk["content"]) > 200 else chunk["content"]
                    })

        # Deduplicate by chunk_id
        seen = set()
        unique_citations = []
        for cit in citations:
            if cit["chunk_id"] not in seen:
                seen.add(cit["chunk_id"])
                unique_citations.append(cit)

        return unique_citations

    def get_model_info(self) -> Dict:
        """Get model configuration."""
        return {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "provider": "Groq",
            "agent_type": "LangChain" if self.agent_executor is None else "ReAct"
        }
