from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from app.core.config import Settings


def connect(settings: Settings):
    return psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        connect_timeout=settings.dependency_timeout,
        row_factory=dict_row,
        options="-c statement_timeout=15000",
    )


def migrate(settings: Settings) -> None:
    with connect(settings) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(17382001)")
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version text PRIMARY KEY)")
        for path in sorted(Path(__file__).with_name("migrations").glob("*.sql")):
            if not conn.execute(
                "SELECT version FROM schema_migrations WHERE version = %s", (path.name,)
            ).fetchone():
                conn.execute(path.read_text())
                conn.execute("INSERT INTO schema_migrations VALUES (%s)", (path.name,))


if __name__ == "__main__":
    migrate(Settings())
