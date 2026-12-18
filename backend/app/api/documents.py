import uuid
from datetime import datetime
from typing import Annotated, Literal

import psycopg
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel

from app.api.health import get_settings
from app.core.config import Settings
from app.core.limits import QuotaExceeded
from app.ingestion import repository
from app.ingestion.extract import IngestionError, identify_file
from app.ingestion.worker import notify

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


class Document(BaseModel):
    id: uuid.UUID
    name: str
    mime: str
    sha256: str
    size_bytes: int
    status: Literal["queued", "processing", "ready", "failed"]
    page_count: int
    chunk_count: int
    chunk_size: int
    chunk_overlap: int
    chunk_strategy: Literal["fixed", "sentence", "semantic"] = "fixed"
    semantic_threshold: float = 0.35
    embedding_model: str
    attempts: int
    error_code: str | None
    created_at: datetime
    updated_at: datetime


class Submission(BaseModel):
    document: Document
    duplicate: bool


@router.post("", status_code=202, response_model=Submission)
def upload(
    response: Response,
    file: Annotated[UploadFile, File()],
    settings: Settings = Depends(get_settings),
    chunk_strategy: Literal["fixed", "sentence", "semantic"] | None = None,
) -> Submission:
    name = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    try:
        if not name or len(name) > 255 or any(ord(c) < 32 for c in name):
            raise HTTPException(400, "invalid_filename")
        content = file.file.read(settings.max_upload_bytes + 1)
        if len(content) > settings.max_upload_bytes:
            raise HTTPException(413, "file_too_large")
        try:
            mime = identify_file(name, content)
        except IngestionError as exc:
            raise HTTPException(400, exc.code) from None
        try:
            config = (
                settings.model_copy(update={"chunk_strategy": chunk_strategy})
                if chunk_strategy
                else settings
            )
            row, duplicate = repository.submit(config, name, mime, content)
        except QuotaExceeded as exc:
            raise HTTPException(409, str(exc)) from None
        except psycopg.Error:
            raise HTTPException(503, "storage_unavailable") from None
        if not duplicate:
            notify(settings)
        if duplicate:
            response.status_code = 200
        return Submission(document=Document.model_validate(row), duplicate=duplicate)
    finally:
        file.file.close()


@router.get("", response_model=list[Document])
def list_uploads(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    settings: Settings = Depends(get_settings),
) -> list[Document]:
    try:
        return [
            Document.model_validate(row)
            for row in repository.list_documents(settings, limit, offset)
        ]
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None


@router.get("/{document_id}", response_model=Document)
def status(document_id: uuid.UUID, settings: Settings = Depends(get_settings)) -> Document:
    try:
        row = repository.get_document(settings, document_id)
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None
    if not row:
        raise HTTPException(404, "document_not_found")
    return Document.model_validate(row)


@router.delete("/{document_id}", status_code=204)
def delete(document_id: uuid.UUID, settings: Settings = Depends(get_settings)) -> Response:
    try:
        removed = repository.delete_document(settings, document_id)
    except psycopg.Error:
        raise HTTPException(503, "storage_unavailable") from None
    if not removed:
        raise HTTPException(404, "document_not_found")
    return Response(status_code=204)
