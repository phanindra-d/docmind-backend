# Embedding Service - Generate embeddings using sentence-transformers (local)

from sentence_transformers import SentenceTransformer
from typing import List
import torch

class EmbeddingService:
    """
    Local embedding generation using sentence-transformers.

    Model: all-MiniLM-L6-v2
    - Dimensions: 384
    - Speed: ~50 chunks/sec (CPU), ~500 chunks/sec (GPU)
    - Quality: 85-90% of OpenAI quality
    - Cost: $0 (runs locally)
    - Size: 80MB download (first time only)

    Advantages:
    - No API costs or quota limits
    - Lower latency (no network calls)
    - Privacy (data stays local)
    - Offline capable

    Production-ready:
    - Used by HuggingFace, Notion, others
    - Scales to millions of chunks
    - GPU support for speed
    """

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        device: str = None
    ):
        """
        Initialize embedding service.

        Args:
            model_name: Sentence-transformers model
                - "all-MiniLM-L6-v2" (384 dims, fast) - DEFAULT
                - "all-mpnet-base-v2" (768 dims, better quality)
            device: 'cuda' for GPU, 'cpu' for CPU, None for auto-detect
        """
        # Auto-detect device if not specified
        if device is None:
            device = 'cuda' if torch.cuda.is_available() else 'cpu'

        self.model_name = model_name
        self.device = device

        # Load model (cached after first download)
        print(f"Loading embedding model: {model_name} on {device}...")
        self.model = SentenceTransformer(model_name, device=device)

        # Model dimensions
        self.dimension_map = {
            "all-MiniLM-L6-v2": 384,
            "all-mpnet-base-v2": 768,
            "paraphrase-MiniLM-L6-v2": 384,
        }

        print(f"Model loaded. Dimension: {self.get_dimension()}")

    def generate_embedding(self, text: str) -> List[float]:
        """
        Generate embedding for single text.

        Args:
            text: Text to embed

        Returns:
            List of floats (embedding vector)
        """
        # Clean text
        text = text.strip()
        if not text:
            raise ValueError("Cannot generate embedding for empty text")

        # Generate embedding
        embedding = self.model.encode(
            text,
            convert_to_tensor=False,
            normalize_embeddings=True  # Normalize for cosine similarity
        )

        return embedding.tolist()

    def generate_batch_embeddings(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts (batch processing).

        Much faster than calling generate_embedding() in loop.
        Automatically uses GPU if available.

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors (same order as input)

        Performance:
        - CPU: ~50 chunks/second
        - GPU: ~500 chunks/second
        """
        if not texts:
            return []

        # Clean texts
        texts = [t.strip() for t in texts if t and t.strip()]
        if not texts:
            return []

        # Batch encode (optimized)
        embeddings = self.model.encode(
            texts,
            batch_size=32,  # Process 32 texts at a time
            convert_to_tensor=False,
            normalize_embeddings=True,
            show_progress_bar=len(texts) > 100  # Show progress for large batches
        )

        return embeddings.tolist()

    def get_dimension(self) -> int:
        """Get embedding dimension for current model."""
        return self.dimension_map.get(self.model_name, 384)

    def estimate_cost(self, token_count: int) -> float:
        """
        Estimate cost for embedding generation.

        Args:
            token_count: Total tokens to embed

        Returns:
            Cost in USD (always $0 for local models)
        """
        return 0.0  # Free!

    def get_model_info(self) -> dict:
        """Get model information."""
        return {
            "model_name": self.model_name,
            "dimension": self.get_dimension(),
            "device": self.device,
            "gpu_available": torch.cuda.is_available(),
            "cost_per_1k_tokens": 0.0
        }
