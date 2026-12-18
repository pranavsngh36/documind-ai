from unittest.mock import MagicMock

import psycopg
from redis.exceptions import ConnectionError

from app.core.config import Settings
from app.services import health


def test_vector_extension_present(monkeypatch):
    connect = MagicMock()
    connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = (True,)
    monkeypatch.setattr(health.psycopg, "connect", connect)
    assert health.check_postgres(Settings()) is True


def test_vector_extension_missing(monkeypatch):
    connect = MagicMock()
    connect.return_value.__enter__.return_value.execute.return_value.fetchone.return_value = (
        False,
    )
    monkeypatch.setattr(health.psycopg, "connect", connect)
    assert health.check_postgres(Settings()) is False


def test_postgres_failure(monkeypatch):
    monkeypatch.setattr(health.psycopg, "connect", MagicMock(side_effect=psycopg.OperationalError))
    assert health.check_postgres(Settings()) is False


def test_redis_ping(monkeypatch):
    redis = MagicMock()
    redis.return_value.__enter__.return_value.ping.return_value = True
    monkeypatch.setattr(health.Redis, "from_url", redis)
    assert health.check_redis(Settings()) is True


def test_redis_failure(monkeypatch):
    monkeypatch.setattr(health.Redis, "from_url", MagicMock(side_effect=ConnectionError))
    assert health.check_redis(Settings()) is False
