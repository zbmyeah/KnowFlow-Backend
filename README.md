# KnowFlow Backend (Scaffold)

This folder contains a minimal FastAPI scaffold for note parsing.

## Goal
- Provide a stable backend structure for your future Docling integration.
- Keep current implementation as a mock example (not real parsing logic).

## Run
```bash
cd d:\KnowFlow\backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## API Example
- `POST /api/v1/parse`
  - multipart form field: `file`
  - returns mock `markdown` and `images` metadata

## Where To Replace With Real Logic
- `app/services/docling_parser.py`
  - function: `parse_with_docling_example(...)`
  - replace with real Docling code and keep response format unchanged.

