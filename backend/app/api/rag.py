from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Path

from app.api.health import get_settings
from app.core.config import Settings
from app.rag import repository
from app.rag.generation import build_answer
from app.rag.models import AnswerResult, AskRequest, PageText, SearchResult
from app.rag.retrieval import RagError, search

router = APIRouter(prefix="/api/v1", tags=["retrieval"])


def retrieve(settings: Settings, request: AskRequest) -> SearchResult:
    try:
        return search(settings, request)
    except RagError as exc:
        raise HTTPException(exc.status, exc.code) from None
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None


@router.post("/retrieval/search", response_model=SearchResult)
def retrieval(request: AskRequest, settings: Settings = Depends(get_settings)) -> SearchResult:
    return retrieve(settings, request)


@router.post("/chat", response_model=AnswerResult)
def chat(request: AskRequest, settings: Settings = Depends(get_settings)) -> AnswerResult:
    try:
        return build_answer(settings, request.question, retrieve(settings, request))
    except RagError as exc:
        raise HTTPException(exc.status, exc.code) from None


@router.get("/documents/{document_id}/pages/{page}", response_model=PageText)
def source_page(
    document_id: UUID,
    page: int = Path(ge=1, le=500),
    settings: Settings = Depends(get_settings),
) -> PageText:
    try:
        row = repository.page_text(settings, document_id, page)
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None
    if not row:
        raise HTTPException(404, "page_not_found")
    return PageText.model_validate(row)
