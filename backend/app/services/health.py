import logging

import psycopg
from redis import Redis
from redis.exceptions import RedisError

from app.core.config import Settings

logger = logging.getLogger(__name__)


def check_postgres(settings: Settings) -> bool:
    try:
        with psycopg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            dbname=settings.postgres_db,
            user=settings.postgres_user,
            password=settings.postgres_password.get_secret_value(),
            connect_timeout=settings.dependency_timeout,
            options="-c statement_timeout=2000",
        ) as connection:
            result = connection.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')"
            ).fetchone()
            return bool(result and result[0])
    except psycopg.Error:
        logger.warning("PostgreSQL readiness check failed")
        return False


def check_redis(settings: Settings) -> bool:
    try:
        with Redis.from_url(
            settings.redis_url.get_secret_value(),
            socket_connect_timeout=settings.dependency_timeout,
            socket_timeout=settings.dependency_timeout,
            retry_on_timeout=False,
        ) as client:
            return bool(client.ping())
    except RedisError:
        logger.warning("Redis readiness check failed")
        return False
