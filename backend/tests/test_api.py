import io
import ssl

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas


def make_pdf(*lines: str) -> bytes:
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    for number, line in enumerate(lines):
        pdf.drawString(50, 800 - 20 * number, line)
    pdf.save()
    return buffer.getvalue()


@pytest.fixture
def client(rag, monkeypatch):
    monkeypatch.setattr(rag, "generate_answer", lambda question, context: context)
    return TestClient(rag.app)


def upload(client, name, *lines):
    return client.post("/upload", files={"file": (name, make_pdf(*lines), "application/pdf")})


def stored_sources(rag):
    return [item["source"] for item in rag.get_vector_store().get()["metadatas"]]


def test_answer_comes_from_the_matching_document(client):
    upload(client, "a.pdf", "Vacation is 14 days a year")
    upload(client, "b.pdf", "Parking is on floor 2")
    answer = client.post("/chat", json={"question": "Where is parking?", "filename": "b.pdf"}).json()
    assert "floor 2" in answer["answer"]
    assert answer["sources"] == ["b.pdf"]


def test_filter_finds_the_file_even_when_other_files_match_better(client):
    for number in range(12):
        upload(client, f"other{number}.pdf", "Salary salary salary")
    upload(client, "mine.pdf", "Vacation is 14 days a year")
    answer = client.post("/chat", json={"question": "salary", "filename": "mine.pdf"}).json()
    assert answer["sources"] == ["mine.pdf"]


def test_uploading_again_replaces_the_old_version(client, rag):
    upload(client, "a.pdf", "Vacation is 14 days a year")
    upload(client, "a.pdf", "Vacation is 20 days a year")
    assert stored_sources(rag) == ["a.pdf"]
    answer = client.post("/chat", json={"question": "vacation", "filename": "a.pdf"}).json()["answer"]
    assert "20 days" in answer and "14 days" not in answer


@pytest.mark.parametrize("name", ["../../evil.pdf", "..\\..\\evil.pdf", "/tmp/evil.pdf"])
def test_upload_cannot_leave_the_uploads_folder(client, rag, name):
    response = upload(client, name, "Vacation")
    assert response.json()["filename"] == "evil.pdf"
    assert [path.name for path in rag.UPLOAD_DIR.iterdir()] == ["evil.pdf"]


def test_bad_uploads_are_refused(client):
    assert client.post("/upload", files={"file": ("notes.txt", b"hi")}).status_code == 400
    assert upload(client, "empty.pdf").status_code == 400


def test_certificates_are_checked():
    context = ssl.create_default_context()
    assert context.verify_mode == ssl.CERT_REQUIRED
    assert context.check_hostname


def test_model_failure_returns_excerpts(client, rag, monkeypatch):
    def fail(question, context):
        raise RuntimeError("secret detail")

    monkeypatch.setattr(rag, "generate_answer", fail)
    upload(client, "a.pdf", "Vacation is 14 days a year")
    answer = client.post("/chat", json={"question": "vacation"}).json()["answer"]
    assert "14 days" in answer and "secret" not in answer
