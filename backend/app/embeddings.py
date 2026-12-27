"""Embedding models: turn text into vectors, so texts with a similar meaning are close together.

EMBEDDING_PROVIDER=gemini (default) uses the same GOOGLE_API_KEY as the answers.
EMBEDDING_PROVIDER=local runs a multilingual model on this computer (needs requirements-local.txt).
"""
import os

from langchain_core.embeddings import Embeddings

GEMINI_EMBEDDING_MODEL = "models/gemini-embedding-001"
LOCAL_EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def get_provider() -> str:
    provider = os.getenv("EMBEDDING_PROVIDER", "gemini").strip().lower()
    if provider not in {"gemini", "local"}:
        raise RuntimeError("EMBEDDING_PROVIDER must be 'gemini' or 'local'")
    return provider


def create_embeddings() -> Embeddings:
    if get_provider() == "local":
        from langchain_huggingface import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(model_name=LOCAL_EMBEDDING_MODEL)

    from langchain_google_genai import GoogleGenerativeAIEmbeddings

    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise RuntimeError("GOOGLE_API_KEY is not set")
    return GoogleGenerativeAIEmbeddings(model=GEMINI_EMBEDDING_MODEL, google_api_key=api_key)
