import hashlib
import uuid

from app.core.config import Settings
from app.core.limits import QuotaExceeded, lock_workspace
from app.ingestion.db import connect
from app.ingestion.embeddings import model_name
from app.ingestion.extract import Chunk, Page

FIELDS = (
    "id,name,mime,sha256,size_bytes,status,page_count,chunk_count,"
    "chunk_size,chunk_overlap,chunk_strategy,semantic_threshold,embedding_model,attempts,error_code,created_at,updated_at"
)


def submit(settings: Settings, name: str, mime: str, content: bytes):
    digest = hashlib.sha256(content).hexdigest()
    with connect(settings) as conn:
        lock_workspace(conn, settings.workspace_id)
        existing = conn.execute(
            f"SELECT {FIELDS} FROM documents WHERE workspace_id=%s AND sha256=%s",
            (settings.workspace_id, digest),
        ).fetchone()
        if existing:
            return existing, True
        usage = conn.execute(
            "SELECT count(*) AS n, coalesce(sum(size_bytes),0) AS bytes "
            "FROM documents WHERE workspace_id=%s",
            (settings.workspace_id,),
        ).fetchone()
        if (
            usage["n"] >= settings.workspace_max_documents
            or usage["bytes"] + len(content) > settings.workspace_max_bytes
        ):
            raise QuotaExceeded("document_quota_exceeded")
        row = conn.execute(
            f"""INSERT INTO documents
            (id,name,mime,sha256,content,size_bytes,chunk_size,chunk_overlap,
             embedding_model,max_attempts,chunk_strategy,semantic_threshold,workspace_id)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            RETURNING {FIELDS}""",
            (
                uuid.uuid4(),
                name,
                mime,
                digest,
                content,
                len(content),
                settings.chunk_size,
                settings.chunk_overlap,
                model_name(settings),
                settings.job_max_attempts,
                settings.chunk_strategy,
                settings.semantic_threshold,
                settings.workspace_id,
            ),
        ).fetchone()
        return row, False


def list_documents(settings: Settings, limit: int, offset: int):
    with connect(settings) as conn:
        return conn.execute(
            f"SELECT {FIELDS} FROM documents WHERE workspace_id=%s "
            "ORDER BY created_at DESC,id LIMIT %s OFFSET %s",
            (settings.workspace_id, limit, offset),
        ).fetchall()


def get_document(settings: Settings, document_id: uuid.UUID):
    with connect(settings) as conn:
        return conn.execute(
            f"SELECT {FIELDS} FROM documents WHERE id=%s AND workspace_id=%s",
            (document_id, settings.workspace_id),
        ).fetchone()


def delete_document(settings: Settings, document_id: uuid.UUID) -> bool:
    with connect(settings) as conn:
        return (
            conn.execute(
                "DELETE FROM documents WHERE id=%s AND workspace_id=%s",
                (document_id, settings.workspace_id),
            ).rowcount
            == 1
        )


def claim(settings: Settings):
    token = uuid.uuid4()
    with connect(settings) as conn:
        # Terminally fail exhausted crashed jobs; reclaim expired leases otherwise.
        conn.execute("""UPDATE documents SET status='failed',error_code='worker_lease_expired',
            claim_id=NULL,lease_until=NULL,updated_at=now()
            WHERE status='processing' AND lease_until <= now() AND attempts >= max_attempts""")
        return conn.execute(
            """WITH candidate AS (
                SELECT id FROM documents WHERE attempts < max_attempts AND
                 ((status='queued' AND available_at<=now()) OR
                  (status='processing' AND lease_until<=now()))
                ORDER BY available_at,created_at FOR UPDATE SKIP LOCKED LIMIT 1
            ) UPDATE documents d SET status='processing',attempts=d.attempts+1,
            claim_id=%s,lease_until=now()+(%s * interval '1 second'),
            error_code=NULL,updated_at=now()
            FROM candidate c WHERE d.id=c.id RETURNING d.*""",
            (token, settings.job_lease_seconds),
        ).fetchone()


def renew(settings: Settings, job: dict) -> bool:
    with connect(settings) as conn:
        return (
            conn.execute(
                """UPDATE documents SET lease_until=now()+(%s * interval '1 second')
            WHERE id=%s AND claim_id=%s AND status='processing' AND lease_until>now()""",
                (settings.job_lease_seconds, job["id"], job["claim_id"]),
            ).rowcount
            == 1
        )


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(str(x) for x in vector) + "]"


def complete(
    settings: Settings,
    job: dict,
    pages: list[Page],
    chunks: list[Chunk],
    vectors: list[list[float]],
) -> bool:
    with connect(settings) as conn:
        active = conn.execute(
            """SELECT id FROM documents WHERE id=%s AND claim_id=%s
            AND status='processing' AND lease_until>now() FOR UPDATE""",
            (job["id"], job["claim_id"]),
        ).fetchone()
        if not active:
            return False
        conn.execute("DELETE FROM document_pages WHERE document_id=%s", (job["id"],))
        with conn.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO document_pages VALUES (%s,%s,%s)",
                [(job["id"], page.number, page.text) for page in pages],
            )
            cursor.executemany(
                """INSERT INTO document_chunks
                (document_id,ordinal,page,start_offset,end_offset,text_content,embedding)
                VALUES (%s,%s,%s,%s,%s,%s,%s::vector)""",
                [
                    (job["id"], c.ordinal, c.page, c.start, c.end, c.text, vector_literal(v))
                    for c, v in zip(chunks, vectors, strict=True)
                ],
            )
        conn.execute(
            """UPDATE documents SET status='ready',page_count=%s,chunk_count=%s,
            claim_id=NULL,lease_until=NULL,error_code=NULL,updated_at=now() WHERE id=%s""",
            (len(pages), len(chunks), job["id"]),
        )
        return True


def fail(settings: Settings, job: dict, code: str, retryable: bool) -> bool:
    retry = retryable and job["attempts"] < job["max_attempts"]
    with connect(settings) as conn:
        return (
            conn.execute(
                """UPDATE documents SET status=%s,error_code=%s,
            available_at=now()+(%s * interval '1 second'),claim_id=NULL,lease_until=NULL,
            updated_at=now() WHERE id=%s AND claim_id=%s AND status='processing'
            AND lease_until>now()""",
                (
                    "queued" if retry else "failed",
                    code,
                    2 ** job["attempts"],
                    job["id"],
                    job["claim_id"],
                ),
            ).rowcount
            == 1
        )
