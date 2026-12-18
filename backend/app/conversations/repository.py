from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from app.conversations.models import Conversation, ConversationSummary
from app.core.config import Settings
from app.core.limits import lock_workspace
from app.ingestion.db import connect
from app.rag.models import AnswerResult, AskRequest
from app.rag.retrieval import RagError


def recent(settings: Settings, limit: int, offset: int) -> list[ConversationSummary]:
    with connect(settings) as conn:
        rows = conn.execute(
            "SELECT * FROM conversations WHERE workspace_id=%s "
            "ORDER BY updated_at DESC, id LIMIT %s OFFSET %s",
            (settings.workspace_id, limit, offset),
        ).fetchall()
    return [ConversationSummary.model_validate(row) for row in rows]


def _detail(conn, conversation_id: UUID, workspace_id: UUID) -> Conversation:
    row = conn.execute(
        "SELECT * FROM conversations WHERE id=%s AND workspace_id=%s",
        (conversation_id, workspace_id),
    ).fetchone()
    if not row:
        raise RagError("conversation_not_found", 404)
    turns = conn.execute(
        "SELECT * FROM conversation_turns WHERE conversation_id=%s ORDER BY ordinal",
        (conversation_id,),
    ).fetchall()
    return Conversation.model_validate({**row, "turns": turns})


def detail(settings: Settings, conversation_id: UUID) -> Conversation:
    with connect(settings) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        return _detail(conn, conversation_id, settings.workspace_id)


def remove(settings: Settings, conversation_id: UUID) -> None:
    with connect(settings) as conn:
        if not conn.execute(
            "DELETE FROM conversations WHERE id=%s AND workspace_id=%s",
            (conversation_id, settings.workspace_id),
        ).rowcount:
            raise RagError("conversation_not_found", 404)


def save(
    settings: Settings, conversation_id: UUID | None, request: AskRequest, result: AnswerResult
) -> Conversation:
    with connect(settings) as conn:
        # Generation happens outside the write transaction. Fence source deletion before
        # saving and recheck the exact citations, then hold locks through commit.
        docs = conn.execute(
            "SELECT id, status, embedding_model FROM documents "
            "WHERE id=ANY(%s) AND workspace_id=%s ORDER BY id FOR SHARE",
            (request.document_ids, settings.workspace_id),
        ).fetchall()
        if len(docs) != len(request.document_ids) or any(
            d["status"] != "ready" or d["embedding_model"] != result.embedding_model for d in docs
        ):
            raise RagError("source_changed", 409)
        for cite in result.citations:
            if cite.document_id not in request.document_ids:
                raise RagError("source_changed", 409)
            page = conn.execute(
                "SELECT text_content FROM document_pages "
                "WHERE document_id=%s AND page=%s FOR SHARE",
                (cite.document_id, cite.page),
            ).fetchone()
            if not page or page["text_content"][cite.start_offset : cite.end_offset] != cite.quote:
                raise RagError("source_changed", 409)
        if conversation_id is None:
            lock_workspace(conn, settings.workspace_id)
            usage = conn.execute(
                "SELECT count(*) AS n FROM conversations WHERE workspace_id=%s",
                (settings.workspace_id,),
            ).fetchone()
            if usage["n"] >= settings.workspace_max_conversations:
                raise RagError("conversation_quota_exceeded", 409)
            conversation_id = uuid4()
            conn.execute(
                "INSERT INTO conversations(id,title,workspace_id) VALUES (%s,%s,%s)",
                (conversation_id, request.question[:100], settings.workspace_id),
            )
        elif not conn.execute(
            "SELECT id FROM conversations WHERE id=%s AND workspace_id=%s FOR UPDATE",
            (conversation_id, settings.workspace_id),
        ).fetchone():
            raise RagError("conversation_not_found", 404)
        ordinal = conn.execute(
            "SELECT coalesce(max(ordinal),0)+1 AS n FROM conversation_turns "
            "WHERE conversation_id=%s",
            (conversation_id,),
        ).fetchone()["n"]
        if ordinal > 100:
            raise RagError("conversation_turn_limit", 409)
        conn.execute(
            """INSERT INTO conversation_turns
               (id,conversation_id,ordinal,question,document_ids,result)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            (
                uuid4(),
                conversation_id,
                ordinal,
                request.question,
                request.document_ids,
                Jsonb(result.model_dump(mode="json")),
            ),
        )
        conn.execute(
            """INSERT INTO conversation_documents(conversation_id,document_id)
               SELECT %s, unnest(%s::uuid[]) ON CONFLICT DO NOTHING""",
            (conversation_id, request.document_ids),
        )
        conn.execute(
            "UPDATE conversations SET updated_at=now() WHERE id=%s AND workspace_id=%s",
            (conversation_id, settings.workspace_id),
        )
        return _detail(conn, conversation_id, settings.workspace_id)
