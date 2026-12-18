from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Response

from app.api.health import get_settings
from app.api.rag import chat
from app.conversations import repository
from app.conversations.models import Conversation, ConversationSummary
from app.core.config import Settings
from app.rag.models import AskRequest
from app.rag.retrieval import RagError

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationSummary])
def list_conversations(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    settings: Settings = Depends(get_settings),
):
    try:
        return repository.recent(settings, limit, offset)
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None


@router.get("/{conversation_id}", response_model=Conversation)
def get_conversation(conversation_id: UUID, settings: Settings = Depends(get_settings)):
    try:
        return repository.detail(settings, conversation_id)
    except RagError as exc:
        raise HTTPException(exc.status, exc.code) from None
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None


def answer_and_save(settings: Settings, request: AskRequest, conversation_id: UUID | None):
    try:
        if conversation_id:
            existing = repository.detail(settings, conversation_id)
            if len(existing.turns) >= 100:
                raise RagError("conversation_turn_limit", 409)
        result = chat(request, settings)
        return repository.save(settings, conversation_id, request, result)
    except RagError as exc:
        raise HTTPException(exc.status, exc.code) from None
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None


@router.post("", status_code=201, response_model=Conversation)
def create_conversation(request: AskRequest, settings: Settings = Depends(get_settings)):
    return answer_and_save(settings, request, None)


@router.post("/{conversation_id}/turns", response_model=Conversation)
def append_turn(
    conversation_id: UUID, request: AskRequest, settings: Settings = Depends(get_settings)
):
    return answer_and_save(settings, request, conversation_id)


@router.delete("/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, settings: Settings = Depends(get_settings)):
    try:
        repository.remove(settings, conversation_id)
    except RagError as exc:
        raise HTTPException(exc.status, exc.code) from None
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None
    return Response(status_code=204)
