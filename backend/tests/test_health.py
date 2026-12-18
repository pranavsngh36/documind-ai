import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import health

client = TestClient(app)


def test_liveness_without_dependencies():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "0.2.0"}


@pytest.mark.parametrize(
    "database,cache", [(True, True), (False, True), (True, False), (False, False)]
)
def test_readiness(monkeypatch, database, cache):
    monkeypatch.setattr(health, "check_postgres", lambda _: database)
    monkeypatch.setattr(health, "check_redis", lambda _: cache)
    response = client.get("/api/v1/ready")
    assert response.status_code == (200 if database and cache else 503)
    assert response.json() == {
        "status": "ready" if database and cache else "not_ready",
        "postgres_vector": database,
        "redis": cache,
    }


def test_openapi_does_not_expose_credentials():
    schema = client.get("/openapi.json").json()
    assert "parameters" not in schema["paths"]["/api/v1/ready"]["get"]
