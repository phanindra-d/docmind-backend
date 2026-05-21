# DocMind AI - Backend

AI-powered RAG chatbot backend for document-based question answering.

## Quick Start

### 1. Setup Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure Environment
```bash
cp .env.example .env
# Edit .env with your API keys and configuration
```

### 4. Setup Database
```bash
# Create database
createdb docmind_dev

# Run migrations
alembic upgrade head
```

### 5. Run Development Server
```bash
uvicorn app.main:app --reload --port 8000
```

API will be available at: http://localhost:8000
API Documentation: http://localhost:8000/docs

## Project Structure

See `CLAUDE.md` for detailed architecture and development guidelines.

## Tech Stack

- **Framework:** FastAPI
- **Database:** PostgreSQL + SQLAlchemy
- **Vector DB:** Pinecone (configurable)
- **LLM:** OpenAI / Anthropic Claude
- **Document Processing:** LangChain, PyPDF, python-docx

## Development

```bash
# Run tests
pytest

# Format code
black .

# Lint
ruff check .

# Type checking
mypy app/
```

## Documentation

- Full documentation: See `CLAUDE.md`
- API docs: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## License

MIT
