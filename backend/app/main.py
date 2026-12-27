import logging
import os
from functools import lru_cache
from pathlib import Path

import truststore

# Check TLS certificates against the operating system's list. This also works behind a content
# filter or company proxy whose certificate is installed on the computer, so there is no reason
# to turn certificate checks off. Must run before any library opens a connection.
truststore.inject_into_ssl()

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel

from app.embeddings import create_embeddings, get_provider

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent
UPLOAD_DIR = BASE_DIR / "uploads"
DB_DIR = BASE_DIR / "chroma_db"
CHAT_MODEL = "gemini-3.5-flash-lite"
RESULTS_PER_QUESTION = 4

load_dotenv(PROJECT_DIR / ".env")

UPLOAD_DIR.mkdir(exist_ok=True)
DB_DIR.mkdir(exist_ok=True)

logger = logging.getLogger(__name__)

app = FastAPI(title="Smart Document Q&A", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:5173").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class QuestionRequest(BaseModel):
    question: str
    filename: str | None = None


@lru_cache(maxsize=1)
def get_vector_store() -> Chroma:
    # One collection per provider: vectors from two different models cannot be compared.
    return Chroma(
        collection_name=f"smart_docs_{get_provider()}",
        embedding_function=create_embeddings(),
        persist_directory=str(DB_DIR),
        collection_metadata={"hnsw:space": "cosine"},
    )


def safe_filename(filename: str | None) -> str:
    """Keep only the file's own name, so an upload can never be written outside UPLOAD_DIR."""
    name = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].replace("\0", "").strip()
    if name in {"", ".", ".."}:
        raise HTTPException(status_code=400, detail="Missing file name")
    if Path(name).suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are supported for now")
    return name


def index_pdf(file_path: Path) -> int:
    pages = PyPDFLoader(str(file_path)).load()
    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    chunks = [chunk for chunk in splitter.split_documents(pages) if chunk.page_content.strip()]
    if not chunks:
        raise ValueError("No text could be extracted from the PDF")

    for chunk in chunks:
        chunk.metadata = {"source": file_path.name, "page": chunk.metadata.get("page", 0) + 1}

    store = get_vector_store()
    old_ids = store.get(where={"source": file_path.name}, include=[])["ids"]
    new_ids = store.add_documents(chunks)
    # Remove the previous version only after the new one is stored, so a failure loses nothing.
    if old_ids:
        store.delete(ids=old_ids)
    return len(new_ids)


def find_chunks(question: str, filename: str | None = None):
    # The filter runs inside the vector search, so results from other files cannot push out this file's.
    where = {"source": safe_filename(filename)} if filename else None
    return get_vector_store().similarity_search(question, k=RESULTS_PER_QUESTION, filter=where)


def generate_answer(question: str, context: str) -> str:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set")
    llm = ChatGoogleGenerativeAI(model=CHAT_MODEL, temperature=0.2, google_api_key=api_key)
    prompt = (
        "You are a helpful assistant. Answer ONLY using the document context below. "
        "If the answer is not in the context, say that you do not know.\n\n"
        f"Question:\n{question}\n\n"
        f"Relevant Context:\n{context}\n\n"
        "Answer:"
    )
    return llm.invoke(prompt).text


@app.get("/")
def root():
    return {"service": "smart-rag-backend", "status": "ok", "endpoints": ["/health", "/upload", "/chat"]}


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "smart-rag-backend"}


@app.post("/upload")
def upload_document(file: UploadFile = File(...)):
    name = safe_filename(file.filename)
    saved_path = UPLOAD_DIR / name
    saved_path.write_bytes(file.file.read())

    try:
        chunk_count = index_pdf(saved_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Indexing failed")
        raise HTTPException(status_code=500, detail="Failed to index document") from exc

    return {"message": "Document uploaded and indexed", "filename": name, "chunks": chunk_count, "status": "indexed"}


@app.post("/chat")
def answer_question(payload: QuestionRequest):
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    try:
        docs = find_chunks(payload.question, payload.filename)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Retrieval failed")
        raise HTTPException(status_code=500, detail="Failed to retrieve context") from exc

    if not docs:
        return {
            "answer": "No relevant document context was found. Upload a PDF and try again.",
            "sources": [],
            "question": payload.question,
        }

    try:
        answer = generate_answer(payload.question, "\n\n".join(doc.page_content for doc in docs))
    except Exception:
        logger.exception("The model did not answer")
        excerpts = "\n\n".join(f"[{doc.metadata['source']}] {doc.page_content}" for doc in docs[:2])
        answer = f"The model is not available now. These are the most relevant excerpts:\n\n{excerpts}"

    return {
        "answer": answer,
        "sources": sorted({doc.metadata["source"] for doc in docs}),
        "question": payload.question,
    }
