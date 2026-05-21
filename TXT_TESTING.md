# TXT Loader Testing Guide

Comprehensive testing for TXT loader - production speed and accuracy validation.

## Setup

```bash
# Install new dependency
pip install chardet>=5.2.0

# Restart server
uvicorn app.main:app --reload
```

## Test Cases Checklist

### ✅ Basic Tests

- [ ] **Simple UTF-8 text file**
  - Expected: Loads correctly, encoding detected
  - Speed: <0.1s for 1MB

- [ ] **Empty file**
  - Expected: Error "Text file is empty"
  - Speed: Instant

- [ ] **Large file (10MB+)**
  - Expected: Loads successfully
  - Speed: <1s for 10MB, <3s for 50MB

- [ ] **Very large file (100MB+)**
  - Expected: Error "too large" OR loads (if increased limit)
  - Speed: Should reject quickly if over limit

### ✅ Encoding Tests

- [ ] **UTF-8 with BOM**
  - Expected: Loads correctly, BOM handled
  
- [ ] **Latin-1 / ISO-8859-1**
  - Expected: Auto-detects encoding, loads correctly
  
- [ ] **Windows-1252 (CP1252)**
  - Expected: Auto-detects, smart quotes work

- [ ] **UTF-16**
  - Expected: Detects and loads

- [ ] **Mixed/Unknown encoding**
  - Expected: Falls back to UTF-8 with error handling

### ✅ Line Ending Tests

- [ ] **Unix line endings (\\n)**
  - Expected: Loads correctly
  
- [ ] **Windows line endings (\\r\\n)**
  - Expected: Normalized to \\n
  
- [ ] **Mac line endings (\\r)**
  - Expected: Normalized to \\n

- [ ] **Mixed line endings**
  - Expected: All normalized to \\n

### ✅ Content Tests

- [ ] **Plain ASCII text**
  - Expected: Perfect extraction

- [ ] **Unicode characters** (emoji, symbols, accents)
  - Expected: All preserved correctly

- [ ] **Special characters** (tabs, bullets, etc.)
  - Expected: Preserved

- [ ] **Code file** (.txt with code)
  - Expected: Indentation preserved

- [ ] **Log file**
  - Expected: All lines extracted

- [ ] **CSV saved as TXT**
  - Expected: Loads (but better use CSV loader)

## Test Files to Create

```bash
# Create test directory
mkdir -p tests/fixtures/txt

cd tests/fixtures/txt
```

### 1. Simple UTF-8
```bash
echo "Hello World
This is a test file.
Line 3 with special chars: é à ñ
End of file." > simple.txt
```

### 2. Large File
```bash
# Generate 10MB file
for i in {1..100000}; do 
    echo "Line $i: Lorem ipsum dolor sit amet, consectetur adipiscing elit." >> large.txt
done
```

### 3. Unicode Test
```bash
echo "Unicode test: 
Emoji: 😀 🎉 🚀
Chinese: 你好世界
Arabic: مرحبا
Math: ∑ ∫ √ π
Symbols: © ® ™" > unicode.txt
```

### 4. Different Encodings

**Latin-1:**
```bash
# On Windows PowerShell:
"Café résumé naïve" | Out-File -Encoding Latin1 latin1.txt

# On Linux:
echo "Café résumé naïve" | iconv -t ISO-8859-1 > latin1.txt
```

**Windows-1252:**
```bash
# Create file with smart quotes
echo ""Hello" – 'World'" > windows1252.txt
```

### 5. Code File
```bash
cat > code.txt << 'EOF'
def hello_world():
    """Docstring"""
    print("Hello, World!")
    
if __name__ == "__main__":
    hello_world()
EOF
```

### 6. Log File
```bash
cat > server.log << 'EOF'
2024-01-15 10:30:00 INFO Server started
2024-01-15 10:30:01 DEBUG Loading config
2024-01-15 10:30:02 INFO Ready to accept connections
2024-01-15 10:35:00 ERROR Connection failed: timeout
2024-01-15 10:35:01 WARN Retrying connection
EOF
```

## Quick Test Files Download

```bash
# Simple text
curl -o simple.txt https://www.gutenberg.org/files/1342/1342-0.txt

# Large text (Pride and Prejudice - 700KB)
curl -o book.txt https://www.gutenberg.org/cache/epub/1342/pg1342.txt
```

## Testing in Swagger UI

### 1. Open Swagger
http://localhost:8000/docs

### 2. Test Endpoint
`POST /api/v1/documents/upload`

### 3. Upload TXT files

**Test 1: Simple Text**
- Upload: simple.txt
- Expected Response:
```json
{
  "success": true,
  "file_name": "simple.txt",
  "file_type": ".txt",
  "metadata": {
    "file_name": "simple.txt",
    "file_size": 123,
    "file_type": "text",
    "encoding": "utf-8",
    "line_count": 4,
    "character_count": 95,
    "word_count": 15,
    "page_count": 1,
    "is_searchable": true
  },
  "page_count": 1,
  "total_characters": 95,
  "is_searchable": true,
  "first_page_preview": "Hello World...",
  "full_text": "Hello World\nThis is a test..."
}
```

**Test 2: Large File (700KB book)**
- Upload: book.txt
- Check: Processing time <1s
- Check: All text extracted
- Check: Character count ~700,000

**Test 3: Unicode**
- Upload: unicode.txt
- Check: Emoji preserved
- Check: All special characters intact

**Test 4: Different Encoding**
- Upload: latin1.txt
- Check: Accented characters correct (é, à, etc.)
- Check: Encoding auto-detected

## Performance Benchmarks

| File Size | Expected Time | Actual Time | Status |
|-----------|---------------|-------------|--------|
| 1KB | <0.01s | | ⬜ |
| 10KB | <0.05s | | ⬜ |
| 100KB | <0.1s | | ⬜ |
| 1MB | <0.3s | | ⬜ |
| 10MB | <1s | | ⬜ |
| 50MB | <3s | | ⬜ |
| 100MB | Error (too large) | | ⬜ |

## Accuracy Tests

### Encoding Detection

Test with different encodings:

| Encoding | Test String | Correctly Detected? | Characters OK? |
|----------|-------------|---------------------|----------------|
| UTF-8 | "Hello 世界" | ⬜ | ⬜ |
| UTF-8 BOM | (with BOM) | ⬜ | ⬜ |
| Latin-1 | "Café" | ⬜ | ⬜ |
| Windows-1252 | "Smart "quotes"" | ⬜ | ⬜ |
| UTF-16 | (UTF-16 file) | ⬜ | ⬜ |

### Line Ending Normalization

| Line Ending | Normalized? |
|-------------|-------------|
| \\n (Unix) | ⬜ |
| \\r\\n (Windows) | ⬜ |
| \\r (Old Mac) | ⬜ |
| Mixed | ⬜ |

### Content Preservation

| Content Type | Preserved? |
|--------------|------------|
| Plain text | ⬜ |
| Unicode emoji | ⬜ |
| Code indentation | ⬜ |
| Special chars (©®™) | ⬜ |
| Tabs | ⬜ |
| Multiple spaces | ⬜ |

## Error Handling Tests

### Expected Errors

- [ ] **Empty file**
  - Status: 400
  - Message: "Text file is empty"

- [ ] **File not found**
  - Status: 500 (internal) or handle in upload
  - Message: File path error

- [ ] **Too large (>100MB)**
  - Status: 400
  - Message: "PDF too large" (reuse error)

- [ ] **Encoding detection fails**
  - Status: 400
  - Message: "Could not detect file encoding"
  - Should rarely happen (has fallbacks)

- [ ] **Binary file uploaded as .txt**
  - Status: 400 or garbled text
  - Should detect via encoding

## Production Checklist

Before moving to DOCX loader, verify:

### Speed ✅
- [ ] 1MB file loads in <0.3s
- [ ] 10MB file loads in <1s
- [ ] 50MB file loads in <3s
- [ ] No memory leaks on large files

### Accuracy ✅
- [ ] UTF-8 files load perfectly
- [ ] Latin-1 files auto-detected
- [ ] Windows-1252 files work
- [ ] All line endings normalized
- [ ] Unicode characters preserved
- [ ] Emoji intact
- [ ] Special characters correct

### Error Handling ✅
- [ ] Empty files rejected
- [ ] Large files (>100MB) rejected
- [ ] Encoding errors handled gracefully
- [ ] Clear error messages

### API ✅
- [ ] Swagger UI works
- [ ] Response format consistent with PDF
- [ ] Metadata accurate
- [ ] Page count = 1
- [ ] Word count accurate

## Python Testing Script

```python
# test_txt_loader.py
from app.ingestion.loaders import LoaderFactory
import time

def test_txt_loader():
    files = [
        ("tests/fixtures/txt/simple.txt", "<1s"),
        ("tests/fixtures/txt/large.txt", "<3s"),
        ("tests/fixtures/txt/unicode.txt", "<1s"),
        ("tests/fixtures/txt/latin1.txt", "<1s"),
    ]
    
    for file_path, expected_time in files:
        print(f"\nTesting: {file_path}")
        print(f"Expected: {expected_time}")
        
        start = time.time()
        try:
            result = LoaderFactory.load(file_path)
            elapsed = time.time() - start
            
            print(f"✓ Success in {elapsed:.3f}s")
            print(f"  Characters: {result['metadata']['character_count']:,}")
            print(f"  Lines: {result['metadata']['line_count']:,}")
            print(f"  Encoding: {result['metadata']['encoding']}")
            print(f"  Preview: {result['text'][:100]}...")
            
        except Exception as e:
            print(f"✗ Error: {e}")

if __name__ == "__main__":
    test_txt_loader()
```

Run:
```bash
python test_txt_loader.py
```

## Success Criteria

✅ **Ready for DOCX** when:
1. All test cases pass
2. Speed benchmarks met
3. Encoding detection works
4. No crashes on edge cases
5. Error messages clear
6. Swagger UI works perfectly

## Next: DOCX Loader

After TXT passes all tests → move to DOCX loader.
