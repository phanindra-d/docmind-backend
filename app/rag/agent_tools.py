# Agent Tools - LangChain tools for ReAct agent

from langchain.tools import tool
from typing import List, Dict
import re


@tool
def extract_citations(
    answer: str,
    chunks: List[Dict],
    mention_patterns: List[str] = None
) -> List[Dict]:
    """
    Extract citations from answer based on page/section mentions.

    Args:
        answer: Generated answer text
        chunks: Retrieved chunks with metadata
        mention_patterns: Optional patterns found in answer (e.g., ["page 3", "page 5"])

    Returns:
        List of citation objects matching frontend format
    """
    citations = []
    mentioned_pages = set()

    # Extract page numbers from answer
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
        # No page mentions - return high-scoring chunks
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


@tool
def validate_sources(answer: str, chunks: List[Dict]) -> Dict:
    """
    Validate that answer claims are supported by chunks.

    Args:
        answer: Generated answer text
        chunks: Retrieved chunks with metadata

    Returns:
        {
            "valid": bool,
            "unsupported_claims": List[str],
            "confidence": float
        }
    """
    # Simple validation: check if key phrases from answer appear in chunks
    answer_sentences = answer.split('. ')
    chunk_text = ' '.join([c['content'] for c in chunks])

    unsupported = []
    for sentence in answer_sentences:
        # Extract key terms (simple heuristic: words longer than 5 chars)
        key_terms = [w for w in sentence.split() if len(w) > 5]

        # Check if any key terms in chunks
        if key_terms:
            found = any(term.lower() in chunk_text.lower() for term in key_terms)
            if not found:
                unsupported.append(sentence)

    confidence = 1.0 - (len(unsupported) / len(answer_sentences)) if answer_sentences else 0.0

    return {
        "valid": len(unsupported) == 0,
        "unsupported_claims": unsupported,
        "confidence": confidence
    }


@tool
def format_final_answer(
    answer: str,
    citations: List[Dict],
    confidence: float = 1.0
) -> Dict:
    """
    Format final answer in API-compatible format.

    Args:
        answer: Generated answer text
        citations: List of citation objects
        confidence: Confidence score (0-1)

    Returns:
        Dict matching current API format:
        {
            "answer": str,
            "citations": List[Dict],
            "metadata": {"confidence": float, "citation_count": int}
        }
    """
    return {
        "answer": answer,
        "citations": citations,
        "metadata": {
            "confidence": confidence,
            "citation_count": len(citations)
        }
    }
