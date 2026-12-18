from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.rag.models import AnswerResult


class ConversationSummary(BaseModel):
    id: UUID
    title: str
    created_at: datetime
    updated_at: datetime


class Turn(BaseModel):
    id: UUID
    ordinal: int
    question: str
    document_ids: list[UUID]
    result: AnswerResult
    created_at: datetime


class Conversation(ConversationSummary):
    turns: list[Turn]
