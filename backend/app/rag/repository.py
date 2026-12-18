from uuid import UUID

from app.core.config import Settings
from app.ingestion.db import connect
from app.ingestion.repository import vector_literal


def documents(settings: Settings, ids: list[UUID]) -> list[dict]:
    with connect(settings) as conn:
        return conn.execute(
            "SELECT id,status,embedding_model FROM documents "
            "WHERE id=ANY(%s::uuid[]) AND workspace_id=%s",
            (ids, settings.workspace_id),
        ).fetchall()


def nearest(
    settings: Settings, ids: list[UUID], model: str, vector: list[float], limit: int
) -> list[dict]:
    """Exact cosine search within the explicitly selected ready documents of one model."""
    with connect(settings) as conn:
        return conn.execute(
            """SELECT d.id AS document_id,d.name AS document_name,k.ordinal,k.page,
                      k.start_offset,k.end_offset,k.text_content AS text,
                      substring(p.text_content from k.start_offset+1
                        for k.end_offset-k.start_offset) AS page_span,
                      1-(k.embedding <=> %s::vector) AS similarity
               FROM document_chunks k JOIN documents d ON d.id=k.document_id
               JOIN document_pages p ON p.document_id=k.document_id AND p.page=k.page
               WHERE d.id=ANY(%s::uuid[]) AND d.workspace_id=%s
                 AND d.status='ready' AND d.embedding_model=%s
               ORDER BY similarity DESC NULLS LAST,d.id,k.ordinal LIMIT %s""",
            (vector_literal(vector), ids, settings.workspace_id, model, limit),
        ).fetchall()


def page_text(settings: Settings, document_id: UUID, page: int) -> dict | None:
    with connect(settings) as conn:
        return conn.execute(
            """SELECT d.id AS document_id,d.name AS document_name,p.page,p.text_content AS text
               FROM document_pages p JOIN documents d ON d.id=p.document_id
               WHERE d.id=%s AND p.page=%s AND d.workspace_id=%s AND d.status='ready'""",
            (document_id, page, settings.workspace_id),
        ).fetchone()


def keyword(
    settings: Settings, ids: list[UUID], model: str, question: str, limit: int
) -> list[dict]:
    """Rank English full-text matches; no query operators are interpreted."""
    with connect(settings) as conn:
        return conn.execute(
            """WITH query AS (SELECT plainto_tsquery('english', %s) AS q)
               SELECT d.id AS document_id,d.name AS document_name,k.ordinal,k.page,
                      k.start_offset,k.end_offset,k.text_content AS text,
                      substring(p.text_content from k.start_offset+1
                        for k.end_offset-k.start_offset) AS page_span,
                      ts_rank_cd(to_tsvector('english', k.text_content), query.q) AS keyword_score
               FROM document_chunks k JOIN documents d ON d.id=k.document_id
               JOIN document_pages p ON p.document_id=k.document_id AND p.page=k.page
               CROSS JOIN query
               WHERE d.id=ANY(%s::uuid[]) AND d.workspace_id=%s
                 AND d.status='ready' AND d.embedding_model=%s
                 AND to_tsvector('english', k.text_content) @@ query.q
               ORDER BY keyword_score DESC,d.id,k.ordinal LIMIT %s""",
            (question, ids, settings.workspace_id, model, limit),
        ).fetchall()
