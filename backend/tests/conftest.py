import sys
from pathlib import Path

import pytest
from langchain_core.embeddings import Embeddings

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import main  # noqa: E402

TOPICS = ["vacation", "salary", "parking"]


class TopicEmbeddings(Embeddings):
    """Small stand-in for a real model: one dimension per topic word. No network, same result each run."""

    def embed_query(self, text):
        return [0.01 + text.lower().count(topic) for topic in TOPICS]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


@pytest.fixture
def rag(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(main, "DB_DIR", tmp_path / "db")
    monkeypatch.setattr(main, "create_embeddings", TopicEmbeddings)
    main.UPLOAD_DIR.mkdir()
    main.get_vector_store.cache_clear()
    yield main
    main.get_vector_store.cache_clear()
