import math
from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pdf_fixture import make_pdf

from app.core.config import Settings
from app.ingestion import repository, worker
from app.ingestion.embeddings import DIMENSIONS, HASH_MODEL, HashEmbedding, validate_vectors
from app.ingestion.extract import IngestionError, Page, chunk_pages, extract_pages, identify_file
from app.main import app


@pytest.mark.parametrize(
    ("name", "content", "code"),
    [
        ("empty.txt", b"", "empty_file"),
        ("bad.pdf", b"text", "unsupported_file"),
        ("binary.txt", b"\xff", "invalid_utf8"),
        ("binary.txt", b"a\x00b", "invalid_text"),
        ("bad.exe", b"abc", "unsupported_file"),
    ],
)
def test_reject_upload(name, content, code):
    with pytest.raises(IngestionError, match=code):
        identify_file(name, content)


def test_100_page_pdf_and_provenance():
    content = make_pdf(100)
    pages = extract_pages(content, identify_file("report.pdf", content), Settings())
    assert len(pages) == 100
    assert "page 100 reference" in pages[-1].text
    chunks = chunk_pages(pages, 500, 100)
    assert len(chunks) == 100
    assert [chunk.page for chunk in chunks] == list(range(1, 101))
    assert all(pages[c.page - 1].text[c.start : c.end] == c.text for c in chunks)


@pytest.mark.parametrize(
    ("content", "code"),
    [
        (make_pdf(1, blank=True), "no_extractable_text"),
        (b"%PDF-1.4\ncorrupt", "invalid_pdf"),
        (make_pdf(2), "too_many_pages"),
    ],
)
def test_bad_pdf(content, code):
    with pytest.raises(IngestionError, match=code):
        extract_pages(content, "application/pdf", Settings(max_pdf_pages=1))


def test_text_page_offsets_overlap_and_unicode():
    pages = extract_pages(
        "alpha βeta gamma delta epsilon zeta\fnew page".encode(), "text/plain", Settings()
    )
    chunks = chunk_pages(pages, 4, 2)
    assert [c.text for c in chunks] == [
        "alpha βeta gamma delta",
        "gamma delta epsilon zeta",
        "new page",
    ]
    assert all(pages[c.page - 1].text[c.start : c.end] == c.text for c in chunks)


def test_invalid_chunk_config():
    with pytest.raises(ValueError):
        chunk_pages([Page(1, "text")], 4, 4)
    with pytest.raises(ValueError):
        Settings(chunk_size=32, chunk_overlap=32)


def test_embedding_vectors():
    provider = HashEmbedding()
    vectors = provider.embed(["evidence words", "evidence words", "different"])
    validate_vectors(vectors, 3)
    assert vectors[0] == vectors[1] != vectors[2]
    assert len(vectors[0]) == DIMENSIONS
    assert math.isclose(sum(x * x for x in vectors[0]), 1)
    with pytest.raises(ValueError):
        validate_vectors([[0.0] * DIMENSIONS], 1)


def job(content=b"source evidence", mime="text/plain"):
    return {
        "id": uuid4(),
        "claim_id": uuid4(),
        "content": content,
        "mime": mime,
        "chunk_size": 32,
        "chunk_overlap": 5,
        "embedding_model": HASH_MODEL,
        "attempts": 1,
        "max_attempts": 3,
    }


def test_worker_success(monkeypatch):
    complete = MagicMock(return_value=True)
    monkeypatch.setattr(repository, "renew", lambda *_: True)
    monkeypatch.setattr(repository, "complete", complete)
    worker.process(Settings(), job(make_pdf(100), "application/pdf"))
    args = complete.call_args.args
    assert len(args[2]) == len(args[3]) == len(args[4]) == 100
    assert len(args[4][0]) == DIMENSIONS


def test_worker_lost_lease(monkeypatch):
    complete = MagicMock()
    monkeypatch.setattr(repository, "renew", lambda *_: False)
    monkeypatch.setattr(repository, "complete", complete)
    worker.process(Settings(), job())
    complete.assert_not_called()


@pytest.mark.parametrize(
    ("content", "mime", "retryable"),
    [
        (b"%PDF-corrupt", "application/pdf", False),
        (b"evidence", "text/plain", True),
    ],
)
def test_worker_failure(monkeypatch, content, mime, retryable):
    failure = MagicMock()
    monkeypatch.setattr(repository, "fail", failure)
    monkeypatch.setattr(repository, "renew", lambda *_: True)
    if retryable:
        monkeypatch.setattr(worker, "provider_for", MagicMock(side_effect=RuntimeError))
    worker.process(Settings(), job(content, mime))
    assert failure.call_args.kwargs["retryable"] == retryable


def row():
    return {
        "id": uuid4(),
        "name": "sample.txt",
        "mime": "text/plain",
        "sha256": "a" * 64,
        "size_bytes": 6,
        "status": "queued",
        "page_count": 0,
        "chunk_count": 0,
        "chunk_size": 500,
        "chunk_overlap": 100,
        "embedding_model": HASH_MODEL,
        "attempts": 0,
        "error_code": None,
        "created_at": datetime.now(UTC),
        "updated_at": datetime.now(UTC),
    }


@pytest.mark.parametrize("duplicate", [False, True])
def test_api_upload(monkeypatch, duplicate):
    monkeypatch.setattr(repository, "submit", lambda *_: (row(), duplicate))
    monkeypatch.setattr("app.api.documents.notify", lambda _: None)
    response = TestClient(app).post("/api/v1/documents", files={"file": ("sample.txt", b"source")})
    assert response.status_code == (200 if duplicate else 202)
    data = response.json()
    assert data["duplicate"] == duplicate
    assert "content" not in data["document"]


def test_api_invalid_and_large(monkeypatch):
    from app.api.health import get_settings

    app.dependency_overrides[get_settings] = lambda: Settings(max_upload_bytes=1024)
    try:
        client = TestClient(app)
        assert (
            client.post("/api/v1/documents", files={"file": ("bad.pdf", b"no")}).status_code == 400
        )
        assert (
            client.post("/api/v1/documents", files={"file": ("big.txt", b"x" * 1025)}).status_code
            == 413
        )
    finally:
        app.dependency_overrides.clear()


def test_api_list_status_and_delete(monkeypatch):
    document = row()
    monkeypatch.setattr(repository, "list_documents", lambda *_: [document])
    monkeypatch.setattr(repository, "get_document", lambda *_: document)
    monkeypatch.setattr(repository, "delete_document", lambda *_: True)
    client = TestClient(app)
    assert len(client.get("/api/v1/documents").json()) == 1
    assert client.get(f"/api/v1/documents/{document['id']}").json()["status"] == "queued"
    assert client.delete(f"/api/v1/documents/{document['id']}").status_code == 204
    monkeypatch.setattr(repository, "get_document", lambda *_: None)
    assert client.get(f"/api/v1/documents/{document['id']}").status_code == 404


def test_openai_provider_mock(monkeypatch):
    import httpx

    from app.ingestion.embeddings import OPENAI_MODEL, provider_for

    response = MagicMock()
    response.json.return_value = {"data": [{"index": 0, "embedding": [1.0] * DIMENSIONS}]}
    client = MagicMock()
    client.__enter__.return_value.post.return_value = response
    monkeypatch.setattr(httpx, "Client", lambda **_: client)
    settings = Settings(embedding_provider="openai", openai_api_key="test-only")
    result = provider_for(settings, OPENAI_MODEL).embed(["evidence"])
    validate_vectors(result, 1)
    assert client.__enter__.return_value.post.call_args.kwargs["json"]["dimensions"] == DIMENSIONS
    assert client.__enter__.return_value.post.call_args.args[0].endswith("/embeddings")
    with pytest.raises(ValueError):
        Settings(embedding_provider="openai", openai_api_key="")
    with pytest.raises(ValueError):
        provider_for(Settings(), OPENAI_MODEL)


def test_upload_origin_guard():
    client = TestClient(app)
    response = client.post(
        "/api/v1/documents",
        files={"file": ("test.txt", b"text")},
        headers={"origin": "https://untrusted.example"},
    )
    assert response.status_code == 403


def test_api_storage_error(monkeypatch):
    import psycopg

    monkeypatch.setattr(repository, "submit", MagicMock(side_effect=psycopg.OperationalError))
    response = TestClient(app).post("/api/v1/documents", files={"file": ("test.txt", b"text")})
    assert response.status_code == 503
    assert response.json()["detail"] == "storage_unavailable"
