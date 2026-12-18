from datetime import UTC, datetime
from unittest.mock import MagicMock
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient

from app.api import conversations
from app.main import app
from app.rag.models import AnswerResult
from app.rag.retrieval import RagError

client = TestClient(app)


def test_create_append_and_history(monkeypatch):
    cid, did = uuid4(), uuid4()
    body = {"question": "What is the policy?", "document_ids": [str(did)]}
    answer = AnswerResult(
        answer="No evidence",
        claims=[],
        citations=[],
        abstained=True,
        reason="no_relevant_evidence",
        embedding_model="hash-words-v1",
        answer_provider="extractive",
    )
    now = datetime.now(UTC)
    data = {"id": cid, "title": body["question"], "created_at": now, "updated_at": now, "turns": []}
    generate = MagicMock(return_value=answer)
    save = MagicMock(return_value=data)
    monkeypatch.setattr(conversations, "chat", generate)
    monkeypatch.setattr(conversations.repository, "save", save)
    monkeypatch.setattr(conversations.repository, "detail", lambda *_: MagicMock(turns=[]))
    assert client.post("/api/v1/conversations", json=body).status_code == 201
    assert save.call_args.args[1] is None
    assert client.post(f"/api/v1/conversations/{cid}/turns", json=body).status_code == 200
    assert save.call_args.args[1] == cid
    assert generate.call_count == 2
    assert save.call_args.args[3] == answer


def test_invalid_missing_and_capped_conversation(monkeypatch):
    cid = uuid4()
    body = {"question": "policy?", "document_ids": [str(uuid4())]}
    path = f"/api/v1/conversations/{cid}"
    generate = MagicMock()
    monkeypatch.setattr(conversations, "chat", generate)
    monkeypatch.setattr(
        conversations.repository, "detail", MagicMock(side_effect=RagError("not_found", 404))
    )
    assert client.get(path).status_code == 404
    assert client.post(path + "/turns", json=body).status_code == 404
    monkeypatch.setattr(conversations.repository, "detail", lambda *_: MagicMock(turns=[0] * 100))
    assert client.post(path + "/turns", json=body).status_code == 409
    assert not generate.called
    assert (
        client.post("/api/v1/conversations", json={"question": "", "document_ids": []}).status_code
        == 422
    )
    assert client.get("/api/v1/conversations?limit=101").status_code == 422


def test_conversation_errors_and_guard(monkeypatch):
    path = "/api/v1/conversations"
    monkeypatch.setattr(
        conversations.repository, "recent", MagicMock(side_effect=psycopg.OperationalError)
    )
    assert client.get(path).status_code == 503
    monkeypatch.setattr(conversations.repository, "remove", MagicMock())
    assert client.delete(f"{path}/{uuid4()}").status_code == 204
    assert client.post(path, json={}, headers={"origin": "https://bad.example"}).status_code == 403
    assert client.post(path, content=b"x" * 18000).status_code == 413
