# Test script for TextSplitterService

from app.ingestion.splitters.text_splitter import TextSplitterService
from app.ingestion.loaders.factory import LoaderFactory
import time


def test_text_splitter():
    """Test text splitting with real documents."""

    print("=" * 60)
    print("TEXT SPLITTER TEST")
    print("=" * 60)

    # Initialize splitter
    splitter = TextSplitterService(
        chunk_size=500,
        chunk_overlap=100
    )

    print(f"\nConfig:")
    print(f"  Chunk size: 500 tokens")
    print(f"  Overlap: 100 tokens")
    print(f"  Separators: \\n\\n → \\n → . → space")

    # Test files (use any you have)
    test_files = [
        # Add your test file paths here
        # "tests/fixtures/pdf/sample.pdf",
        # "tests/fixtures/docx/simple.docx",
        r"C:\Users\PhanindraDharmavarap\Downloads\2405.15566v1.pdf",
        r"C:\Users\PhanindraDharmavarap\Downloads\cpfr_flow_extracted.txt"
    ]

    # If no test files, create sample text
    if not test_files:
        print("\n\nNo test files provided. Using sample text.")
        sample_text = """
INTRODUCTION

This is a sample document for testing the text splitter.

The text splitter should detect this section header.

Background:
This section talks about the background of the project.
It contains multiple sentences that should be chunked together.

The chunker uses recursive character splitting which preserves semantic boundaries.
This means it splits on paragraphs first, then sentences, then spaces.

METHODOLOGY

This is another section with an ALL CAPS header.

The methodology section describes how we approach the problem.

Results:
Our results show that semantic chunking improves retrieval accuracy.
Each chunk maintains context through overlap.
Deduplication prevents redundant embeddings.

CONCLUSION

In conclusion, this is a well-structured document that demonstrates
the text splitting functionality with section detection and proper chunking.
        """.strip()

        test_splitting(splitter, sample_text, "Sample Text")

    # Test with real files
    for file_path in test_files:
        test_file_splitting(splitter, file_path)


def test_splitting(splitter: TextSplitterService, text: str, name: str):
    """Test splitting on given text."""

    print(f"\n\n{'=' * 60}")
    print(f"Testing: {name}")
    print(f"{'=' * 60}")

    print(f"\nOriginal text length: {len(text)} characters")

    # Split document
    start = time.time()
    chunks = splitter.split_document(
        text=text,
        metadata={
            "doc_id": "test-doc-123",
            "doc_type": "text",
            "source_file": name
        }
    )
    elapsed = time.time() - start

    # Get stats
    stats = splitter.get_stats(chunks)

    print(f"\n✓ Splitting completed in {elapsed:.3f}s")
    print(f"\nStats:")
    print(f"  Total chunks: {stats['total_chunks']}")
    print(f"  Total tokens: {stats['total_tokens']:,}")
    print(f"  Avg tokens/chunk: {stats['avg_tokens_per_chunk']:.1f}")
    print(f"  Unique sections: {stats['unique_sections']}")
    if stats.get('sections'):
        print(f"  Sections found: {', '.join(stats['sections'])}")

    # Show first 3 chunks
    print(f"\n--- First 3 chunks ---")
    for i, chunk in enumerate(chunks[:3]):
        print(f"\nChunk {i + 1}:")
        print(f"  Tokens: {chunk['token_count']}")
        print(f"  Section: '{chunk['metadata']['section']}'")
        print(f"  Hash: {chunk['hash'][:16]}...")
        print(f"  Content preview: {chunk['content'][:100]}...")

    # Check chunk sizes
    print(f"\n--- Chunk size distribution ---")
    token_counts = [c['token_count'] for c in chunks]
    print(f"  Min: {min(token_counts)} tokens")
    print(f"  Max: {max(token_counts)} tokens")
    print(f"  Median: {sorted(token_counts)[len(token_counts)//2]} tokens")

    # Verify deduplication
    unique_hashes = len(set(c['hash'] for c in chunks))
    print(f"\n--- Deduplication ---")
    print(f"  Total chunks: {len(chunks)}")
    print(f"  Unique hashes: {unique_hashes}")
    if len(chunks) > unique_hashes:
        print(f"  ⚠️ Duplicates removed: {len(chunks) - unique_hashes}")
    else:
        print(f"  ✓ No duplicates")


def test_file_splitting(splitter: TextSplitterService, file_path: str):
    """Test splitting on real file."""

    print(f"\n\n{'=' * 60}")
    print(f"Testing file: {file_path}")
    print(f"{'=' * 60}")

    try:
        # Load document
        print("\n1. Loading document...")
        result = LoaderFactory.load(file_path)

        print(f"   ✓ Loaded: {result['metadata']['file_name']}")
        print(f"   Type: {result['metadata'].get('file_type', 'unknown')}")
        print(f"   Text length: {len(result['text'])} characters")

        # Split
        print("\n2. Splitting into chunks...")
        test_splitting(splitter, result['text'], result['metadata']['file_name'])

    except Exception as e:
        print(f"   ✗ Error: {e}")


if __name__ == "__main__":
    test_text_splitter()
