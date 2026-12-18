from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

RetrievalMode = Literal["vector", "keyword", "hybrid"]
Reranker = Literal["none", "lexical"]


class RetrievalConfig(BaseModel):
    retrieval_mode: RetrievalMode = "vector"
    reranker: Reranker = "none"
    candidate_pool: int = Field(default=30, ge=10, le=100)
    rrf_k: int = Field(default=60, ge=1, le=100)


class AskRequest(RetrievalConfig):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=1200)
    document_ids: list[UUID] = Field(min_length=1, max_length=20)
    top_k: int = Field(default=5, ge=1, le=10)

    @field_validator("question")
    @classmethod
    def non_blank(cls, value: str) -> str:
        value = value.strip()
        if not value or not any(char.isalnum() for char in value):
            raise ValueError("question must contain words or numbers")
        return value

    @field_validator("document_ids")
    @classmethod
    def unique_ids(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("document IDs must be unique")
        return value


class Evidence(BaseModel):
    source_id: str
    document_id: UUID
    document_name: str
    page: int = Field(ge=1)
    ordinal: int = Field(ge=0)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)
    text: str
    similarity: float | None = None
    keyword_score: float | None = None
    rrf_score: float | None = None
    rerank_score: float | None = None
    ranking_score: float | None = None


class SearchResult(RetrievalConfig):
    embedding_model: str
    evidence: list[Evidence]


class Citation(BaseModel):
    number: int
    source_id: str
    document_id: UUID
    document_name: str
    page: int
    start_offset: int
    end_offset: int
    quote: str


class AnswerClaim(BaseModel):
    text: str
    citation_numbers: list[int]


class AnswerResult(RetrievalConfig):
    answer: str
    claims: list[AnswerClaim]
    citations: list[Citation]
    abstained: bool
    reason: Literal["no_relevant_evidence", "insufficient_evidence", "invalid_model_output"] | None
    embedding_model: str
    answer_provider: Literal["extractive", "openai"]


class PageText(BaseModel):
    document_id: UUID
    document_name: str
    page: int
    text: str
