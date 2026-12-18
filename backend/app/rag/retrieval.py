import math

from app.core.config import Settings
from app.ingestion.embeddings import provider_for, validate_vectors
from app.rag import repository
from app.rag.models import AskRequest, Evidence, SearchResult
from app.rag.ranking import reciprocal_rank_fusion, rerank


class RagError(Exception):
    def __init__(self, code: str, status: int):
        super().__init__(code)
        self.code = code
        self.status = status


def validated_candidates(
    settings: Settings,
    request: AskRequest,
    rows: list[dict],
    channel: str,
) -> list[Evidence]:
    evidence = []
    for row in rows:
        field = "similarity" if channel == "vector" else "keyword_score"
        score = row.get(field)
        text = row["text"]
        if (
            row["document_id"] not in request.document_ids
            or row["page_span"] != text
            or row["end_offset"] - row["start_offset"] != len(text)
            or row["start_offset"] < 0
            or score is None
            or not math.isfinite(score)
            or (channel == "vector" and score < settings.retrieval_min_similarity)
            or (channel == "keyword" and score <= 0)
        ):
            continue
        text = text[:2400]
        if not text.strip():
            continue
        evidence.append(
            Evidence(
                source_id="pending",
                document_id=row["document_id"],
                document_name=row["document_name"],
                page=row["page"],
                ordinal=row["ordinal"],
                start_offset=row["start_offset"],
                end_offset=row["start_offset"] + len(text),
                text=text,
                similarity=max(-1.0, min(1.0, float(score))) if channel == "vector" else None,
                keyword_score=float(score) if channel == "keyword" else None,
                ranking_score=float(score) if channel == "keyword" else None,
            )
        )
    return evidence


def search(settings: Settings, request: AskRequest) -> SearchResult:
    selected = repository.documents(settings, request.document_ids)
    if {row["id"] for row in selected} != set(request.document_ids):
        raise RagError("document_not_found", 404)
    if any(row["status"] != "ready" for row in selected):
        raise RagError("document_not_ready", 409)
    models = {row["embedding_model"] for row in selected}
    if len(models) != 1:
        raise RagError("mixed_embedding_models", 409)
    model = models.pop()
    # Preserve the exact Phase 3 candidate limit for the default vector-only path.
    limit = (
        request.top_k
        if request.retrieval_mode == "vector" and request.reranker == "none"
        else request.candidate_pool
    )
    vectors = []
    keywords = []
    if request.retrieval_mode in ("vector", "hybrid"):
        try:
            embedded = provider_for(settings, model).embed([request.question])
            validate_vectors(embedded, 1)
        except Exception:
            raise RagError("embedding_unavailable", 503) from None
        rows = repository.nearest(settings, request.document_ids, model, embedded[0], limit)
        vectors = validated_candidates(settings, request, rows, "vector")
    if request.retrieval_mode in ("keyword", "hybrid"):
        rows = repository.keyword(settings, request.document_ids, model, request.question, limit)
        keywords = validated_candidates(settings, request, rows, "keyword")
    if request.retrieval_mode == "hybrid":
        candidates = reciprocal_rank_fusion([vectors, keywords], request.rrf_k)
    else:
        candidates = vectors if request.retrieval_mode == "vector" else keywords
    if request.reranker == "lexical":
        candidates = rerank(request.question, candidates)
    evidence = [
        item.model_copy(update={"source_id": f"S{i}"})
        for i, item in enumerate(candidates[: request.top_k], 1)
    ]
    return SearchResult(
        embedding_model=model,
        evidence=evidence,
        **request.model_dump(include={"retrieval_mode", "reranker", "candidate_pool", "rrf_k"}),
    )
