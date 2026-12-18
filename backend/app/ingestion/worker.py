import logging
import time

import psycopg
from redis import Redis
from redis.exceptions import RedisError

from app.core.config import Settings
from app.ingestion import repository
from app.ingestion.embeddings import provider_for, validate_vectors
from app.ingestion.extract import IngestionError, chunk_pages, extract_pages

logger = logging.getLogger(__name__)
QUEUE = "documind:ingestion:wakeup"


def notify(settings: Settings) -> None:
    try:
        with Redis.from_url(
            settings.redis_url.get_secret_value(), socket_connect_timeout=2, socket_timeout=2
        ) as client:
            with client.pipeline() as pipe:
                pipe.lpush(QUEUE, "wake").ltrim(QUEUE, 0, 99).execute()
    except RedisError:
        # The database is the durable queue. A lost wake-up only delays the next poll.
        logger.warning("Ingestion notification unavailable")


def process(settings: Settings, job: dict) -> None:
    try:
        pages = extract_pages(job["content"], job["mime"], settings)
        chunks = chunk_pages(pages, job["chunk_size"], job["chunk_overlap"])
        if not chunks:
            raise IngestionError("no_extractable_text")
        if len(chunks) > 2500 or any(len(chunk.text) > 12000 for chunk in chunks):
            raise IngestionError("chunk_limit")
        provider = provider_for(settings, job["embedding_model"])
        vectors = []
        for start in range(0, len(chunks), 16):
            if not repository.renew(settings, job):
                return
            batch = [chunk.text for chunk in chunks[start : start + 16]]
            embeddings = provider.embed(batch)
            validate_vectors(embeddings, len(batch))
            vectors.extend(embeddings)
        repository.complete(settings, job, pages, chunks, vectors)
    except IngestionError as exc:
        repository.fail(settings, job, exc.code, retryable=False)
    except Exception as exc:
        # No exception messages, document text or API credentials in logs.
        logger.warning("Ingestion attempt failed: %s", type(exc).__name__)
        repository.fail(settings, job, "processing_error", retryable=True)


def run() -> None:
    logging.basicConfig(level=logging.INFO)
    settings = Settings()
    while True:
        try:
            job = repository.claim(settings)
            if job:
                process(settings, job)
                continue
            try:
                with Redis.from_url(
                    settings.redis_url.get_secret_value(),
                    socket_connect_timeout=2,
                    socket_timeout=6,
                ) as client:
                    client.blpop(QUEUE, timeout=3)
            except RedisError:
                time.sleep(3)
        except psycopg.Error:
            logger.warning("Ingestion database unavailable; retrying")
            time.sleep(3)


if __name__ == "__main__":
    run()
