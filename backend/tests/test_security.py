import hashlib
import json
import subprocess
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from redis.exceptions import ConnectionError

from app.core import security
from app.core.config import LOCAL_WORKSPACE, Settings
from app.ingestion import pdf_process, repository
from app.ingestion.extract import IngestionError
from app.main import app

TOKEN = "A" * 43
OWNER = uuid4()
HEADERS = {"Authorization": "Bearer " + TOKEN}


@pytest.fixture
def protected(monkeypatch):
    monkeypatch.setenv("AUTH_MODE", "token")
    monkeypatch.setenv(
        "WORKSPACE_TOKEN_HASHES",
        json.dumps({str(OWNER): hashlib.sha256(TOKEN.encode()).hexdigest()}),
    )

    async def allow(*_):
        return True

    monkeypatch.setattr(security, "allowed", allow)
    return TestClient(app)


def test_auth_config():
    assert security.authenticate(Settings(), "Bearer " + TOKEN) is None
    with pytest.raises(ValidationError):
        Settings(auth_mode="token")
    with pytest.raises(ValidationError):
        Settings(auth_mode="token", workspace_token_hashes={OWNER: "plaintext"})
    with pytest.raises(ValidationError):
        Settings(allowed_origins=["*"])


def test_local_session():
    res = TestClient(app).get("/api/v1/session")
    assert res.json() == {"mode": "local", "workspace_id": str(LOCAL_WORKSPACE)}


@pytest.mark.parametrize(
    "path", ["/api/v1/documents", "/api/v1/conversations", "/api/v1/session", "/docs"]
)
def test_missing_credentials(protected, path):
    res = protected.get(path)
    assert res.status_code == 401 and res.headers["www-authenticate"] == "Bearer"


def test_invalid_and_authenticated_scope(protected, monkeypatch):
    assert (
        protected.get(
            "/api/v1/session", headers={"authorization": "Bearer " + "B" * 43}
        ).status_code
        == 401
    )

    def scoped(settings, *_):
        assert settings.workspace_id == OWNER
        return []

    monkeypatch.setattr(repository, "list_documents", scoped)
    res = protected.get("/api/v1/documents", headers={**HEADERS, "x-workspace-id": str(uuid4())})
    assert res.status_code == 200 and res.json() == []
    assert res.headers["cache-control"] == "no-store"
    assert len(res.headers["x-request-id"]) == 32
    assert protected.get("/api/v1/health").status_code == 200


def test_all_mutations_check_origin(protected):
    assert (
        protected.delete(
            "/api/v1/documents/" + str(uuid4()),
            headers={**HEADERS, "Origin": "https://evil.invalid"},
        ).status_code
        == 403
    )


def test_429_and_fail_closed(protected, monkeypatch):
    async def reject(*_):
        return False

    monkeypatch.setattr(security, "allowed", reject)
    res = protected.get("/api/v1/documents", headers=HEADERS)
    assert res.status_code == 429 and res.headers["retry-after"] == "60"

    async def offline(*_):
        raise ConnectionError("sensitive")

    monkeypatch.setattr(security, "allowed", offline)
    res = protected.get("/api/v1/documents", headers=HEADERS)
    assert res.status_code == 503 and res.json()["detail"] == "rate_limiter_unavailable"


def test_expensive_bucket(protected, monkeypatch):
    calls = []

    async def allow(settings, key, limit):
        calls.append((key, limit))
        return not key.startswith("expensive:")

    monkeypatch.setattr(security, "allowed", allow)
    assert protected.post("/api/v1/chat", json={}, headers=HEADERS).status_code == 429
    assert calls == [(f"workspace:{OWNER}", 240), (f"expensive:{OWNER}", 30)]


def test_no_validation_input_echo(protected):
    res = protected.post(
        "/api/v1/chat", json={"question": "SENSITIVE", "document_ids": []}, headers=HEADERS
    )
    assert res.status_code == 422 and "SENSITIVE" not in res.text


def test_logs_redacted(protected, caplog, monkeypatch):
    monkeypatch.setattr(repository, "list_documents", lambda *_: [])
    with caplog.at_level("INFO", logger="uvicorn.error.documind"):
        res = protected.get("/api/v1/documents?marker=PRIVATE", headers=HEADERS)
    assert res.status_code == 200
    assert TOKEN not in caplog.text and "PRIVATE" not in caplog.text
    assert "group=documents" in caplog.text and "status=200" in caplog.text


def test_pdf_timeout_and_crash(monkeypatch):
    monkeypatch.setattr(
        pdf_process.subprocess, "run", MagicMock(side_effect=subprocess.TimeoutExpired("pdf", 25))
    )
    with pytest.raises(IngestionError, match="pdf_parse_timeout"):
        pdf_process.bounded_extract(b"%PDF-x", "application/pdf", Settings())
    monkeypatch.setattr(
        pdf_process.subprocess, "run", MagicMock(return_value=MagicMock(returncode=9))
    )
    with pytest.raises(IngestionError, match="pdf_resource_limit"):
        pdf_process.bounded_extract(b"%PDF-x", "application/pdf", Settings())


def test_actual_body_length_guard():
    res = TestClient(app).post(
        "/api/v1/chat",
        content=b"{}",
        headers={"Content-Length": "1", "Content-Type": "application/json"},
    )
    assert res.status_code == 400
