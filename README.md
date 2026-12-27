# RAG-Based Smart Document Q&A Platform

An AI-powered Retrieval-Augmented Generation (RAG) system that allows users to upload PDF documents and ask questions based on their content.

---

## Overview

The application extracts text from uploaded PDF files, creates embeddings, stores them inside ChromaDB, retrieves relevant document chunks, and generates accurate answers using Google's Gemini model.

---

## Features

- PDF upload
- Automatic document indexing
- Semantic search
- ChromaDB vector database
- Context-aware AI answers
- React frontend
- FastAPI backend
- Docker support

---

## Tech Stack

### Frontend

- React
- Vite

### Backend

- Python
- FastAPI
- LangChain

### Vector Database

- ChromaDB

### AI

- Google Gemini API

### PDF Processing

- PyPDF

---

## Architecture

```
PDF Upload
      │
      ▼
Text Extraction
      │
      ▼
Chunking
      │
      ▼
Embeddings
      │
      ▼
ChromaDB
      │
      ▼
Retriever
      │
      ▼
Gemini
      │
      ▼
Answer
```

---

## Installation

### Backend

```bash
cd backend

pip install -r requirements.txt

uvicorn app.main:app --reload
```

Copy `.env.example` to `.env` in the project folder and set `GOOGLE_API_KEY`.

After an upgrade from version 0.2, upload your documents again: the old index had no real embeddings and is not used.

### Embeddings

| `EMBEDDING_PROVIDER` | Model | Needs |
| --- | --- | --- |
| `gemini` (default) | `gemini-embedding-001` | `GOOGLE_API_KEY` |
| `local` | `paraphrase-multilingual-MiniLM-L12-v2` | `pip install -r requirements-local.txt` and a one-time model download |

### Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
python -m tests.check_semantic_search   # checks the real model with English and Hebrew questions
```

With the `local` model, 7 of the 8 check questions find the right text first. The miss is a Hebrew question about an English text.

### Frontend

```bash
cd frontend

npm install

npm run dev
```

---

## API Endpoints

POST /upload

Upload a PDF document.

POST /chat

Ask a question about uploaded documents.

---

## Limitations

- There are no user accounts: everyone who can reach the server can ask about every uploaded document. Use it on your own computer only.

---

## Future Improvements

- Multiple document collections
- Authentication
- Conversation history
- Streaming responses

---

## License

MIT
