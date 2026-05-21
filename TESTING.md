# Testing Guide - PDF Loader

Quick guide to test PDF loader implementation.

## 1. Install Dependencies

```bash
# Activate virtual environment
cd Docmind_backend
source venv/bin/activate  # Linux/Mac
# OR
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
```

## 2. Get Test PDFs

### Option 1: Download Sample PDFs (Recommended)

**Free sources:**

1. **arXiv.org** (Research papers)
   - URL: https://arxiv.org/
   - Example: https://arxiv.org/pdf/1706.03762.pdf (Attention Is All You Need paper)
   - Good for: Testing multi-page PDFs with text

2. **Project Gutenberg** (Books)
   - URL: https://www.gutenberg.org/
   - Example: https://www.gutenberg.org/files/1342/1342-pdf.pdf (Pride and Prejudice)
   - Good for: Large PDFs

3. **Sample PDFs** (Various)
   - https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf (Simple test)
   - https://www.africau.edu/images/default/sample.pdf (Sample)

4. **Invoice/Form PDFs**
   - https://templates.invoicehome.com/ (Download sample invoices)

### Option 2: Create Your Own

Use any PDF:
- Export from Word/Google Docs
- Print to PDF from browser
- Use PDFtk or similar tools

### Recommended Test Set

Create a `tests/fixtures/` folder with these types:

```
tests/fixtures/
├── simple.pdf          # 1-2 pages, plain text
├── multi_page.pdf      # 10+ pages
├── complex.pdf         # Tables, images, multi-column
├── scanned.pdf         # Image-based PDF (will fail - OCR not implemented)
├── password.pdf        # Password protected (should error)
└── large.pdf           # 50+ pages (test performance)
```

### Quick Test PDF Download

```bash
# Create fixtures directory
mkdir -p tests/fixtures

# Download a simple test PDF
curl -o tests/fixtures/sample.pdf https://www.w3.org/WAI/ER/tests/xhtml/testfiles/resources/pdf/dummy.pdf

# Download research paper
curl -o tests/fixtures/attention.pdf https://arxiv.org/pdf/1706.03762.pdf
```

## 3. Run Server

```bash
# From project root
uvicorn app.main:app --reload --port 8000
```

**Output:**
```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started reloader process
INFO:     Started server process
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

## 4. Test in Swagger UI

### Open Swagger UI

1. Open browser: http://localhost:8000/docs
2. You'll see FastAPI Swagger interface

### Test Endpoint 1: Full PDF Parse

1. Find endpoint: `POST /api/v1/test/pdf`
2. Click "Try it out"
3. Click "Choose File" → select a PDF
4. Click "Execute"

**Expected Response:**
```json
{
  "success": true,
  "file_name": "sample.pdf",
  "metadata": {
    "page_count": 1,
    "author": "",
    "title": "Sample PDF",
    "file_name": "sample.pdf",
    "file_size": 7945,
    "is_searchable": true
  },
  "page_count": 1,
  "total_characters": 234,
  "is_searchable": true,
  "first_page_preview": "This is a sample PDF...",
  "full_text": "Full extracted text here..."
}
```

### Test Endpoint 2: Metadata Only

1. Find endpoint: `POST /api/v1/test/pdf/metadata`
2. Click "Try it out"
3. Upload PDF
4. Click "Execute"

**Expected Response:**
```json
{
  "success": true,
  "file_name": "sample.pdf",
  "page_count": 1
}
```

## 5. Test Different PDFs

### Test Case 1: Simple Text PDF
**Expected:** Success, full text extracted

### Test Case 2: Multi-page PDF (10+ pages)
**Expected:** Success, all pages extracted
**Check:** `page_count` matches actual pages

### Test Case 3: Large PDF (>10MB)
**Expected:** Error if >100MB, success otherwise
**Check:** Processing time (should be <5s for 100 pages)

### Test Case 4: Password Protected PDF
**Expected:** 400 error with message "PDF is password protected"

### Test Case 5: Non-PDF File
**Expected:** 400 error with message "Only PDF files are supported"

### Test Case 6: Corrupt PDF
**Expected:** 400 error with message "PDF file is corrupted"

### Test Case 7: Scanned PDF
**Expected:** 400 error with message "PDF has no extractable text (might be scanned - OCR not implemented yet)"
**Metadata:** `is_searchable: false`

## 6. Performance Benchmarks

| PDF Size | Pages | Expected Time |
|----------|-------|---------------|
| <1MB | 1-5 | <1s |
| 1-5MB | 10-50 | 1-3s |
| 5-10MB | 50-100 | 3-10s |
| 10-50MB | 100-500 | 10-30s |
| >100MB | N/A | Error (too large) |

## 7. Troubleshooting

### Error: "No module named 'fitz'"

**Solution:**
```bash
pip install pymupdf
```

### Error: "Failed to open PDF"

**Possible causes:**
- File is corrupt
- File is password protected
- Not a valid PDF

**Check:** Try opening in Adobe Reader

### Error: "PDF is too large"

**Solution:** Reduce file size or increase `max_file_size_mb` in loader:
```python
pdf_loader = PDFLoader(max_file_size_mb=200)  # Increase to 200MB
```

### Slow Processing

**If >30s for 100-page PDF:**
- Check CPU usage
- Test with simpler PDF
- Verify no antivirus scanning temp files

## 8. Next Steps

After successful testing:

1. ✅ PDF Loader works
2. ⏭️ Build Text Splitter (chunking)
3. ⏭️ Add Embeddings generation
4. ⏭️ Set up Vector Store
5. ⏭️ Complete RAG pipeline

## 9. cURL Testing (Alternative to Swagger)

```bash
# Test PDF upload via command line
curl -X POST "http://localhost:8000/api/v1/test/pdf" \
  -H "accept: application/json" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@tests/fixtures/sample.pdf"
```

## 10. Python Testing (Alternative)

```python
# test_loader.py
from app.ingestion.loaders import PDFLoader

loader = PDFLoader()
result = loader.load("tests/fixtures/sample.pdf")

print(f"Pages: {result['metadata']['page_count']}")
print(f"Characters: {len(result['text'])}")
print(f"Searchable: {result['metadata']['is_searchable']}")
print(f"\nFirst 200 chars:\n{result['text'][:200]}")
```

Run:
```bash
python test_loader.py
```

---

**Success criteria:**
- ✅ Can upload PDF via Swagger UI
- ✅ Text extracted correctly
- ✅ Metadata shows correct page count
- ✅ Processing time <5s for 10-page PDF
- ✅ Error handling works (corrupt, protected PDFs)

Ready to build next component (Text Splitter)?
