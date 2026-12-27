"""Checks a real embedding model: does each question find the right text, with different words?

Run from the backend folder:  python -m tests.check_semantic_search
Uses EMBEDDING_PROVIDER, like the app. It is not part of pytest, because it needs a model or an API key.
"""
from pathlib import Path

import truststore

truststore.inject_into_ssl()

from dotenv import load_dotenv
from langchain_core.vectorstores import InMemoryVectorStore

from app.embeddings import create_embeddings, get_provider

TEXTS = {
    "vacation": "Every employee may take 14 paid days off each year.",
    "parking": "Cars can be left in the garage on floor 2.",
    "salary": "Wages are transferred to the bank on the 9th of each month.",
    "remote": "Staff can work from home two days a week.",
    "sick": "עובד שחלה צריך להביא אישור מרופא.",
}
QUESTIONS = {
    "How long can my holiday be?": "vacation",
    "Where do I put my vehicle?": "parking",
    "When do I get paid?": "salary",
    "Do I have to come to the office every day?": "remote",
    "כמה ימי חופשה יש לי?": "vacation",
    "מתי נכנסת המשכורת?": "salary",
    "What do I need if I am ill?": "sick",
    "איפה מחנים את הרכב?": "parking",
}


def main() -> None:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    store = InMemoryVectorStore(create_embeddings())
    store.add_texts(list(TEXTS.values()), metadatas=[{"topic": topic} for topic in TEXTS])
    correct = 0
    for question, expected in QUESTIONS.items():
        found = store.similarity_search(question, k=1)[0].metadata["topic"]
        correct += found == expected
        print(f"{'OK  ' if found == expected else 'MISS'} {question} -> {found}")
    print(f"{get_provider()}: {correct}/{len(QUESTIONS)} questions found the right text first")


if __name__ == "__main__":
    main()
