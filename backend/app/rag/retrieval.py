import math

from app.core.config import Settings
from app.ingestion.embeddings import provider_for, validate_vectors
from app.rag import repository
from app.rag.models import AskRequest, Evidence, SearchResult


class RagError(Exception):
    def __init__(self, code: str, status: int):
        super().__init__(code)
        self.code = code
        self.status = status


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
    try:
        vectors = provider_for(settings, model).embed([request.question])
        validate_vectors(vectors, 1)
    except Exception:
        raise RagError("embedding_unavailable", 503) from None
    rows = repository.nearest(settings, request.document_ids, model, vectors[0], request.top_k)
    evidence = []
    for row in rows:
        score = row["similarity"]
        text = row["text"]
        # Verify evidence is exactly the persisted page span, not merely an existing chunk ID.
        if (
            row["document_id"] not in request.document_ids
            or row["page_span"] != text
            or row["end_offset"] - row["start_offset"] != len(text)
            or score is None
            or not math.isfinite(score)
            or score < settings.retrieval_min_similarity
        ):
            continue
        # Bound returned evidence / LLM context. Truncation preserves exact offsets.
        text = text[:2400]
        if not text.strip():
            continue
        evidence.append(
            Evidence(
                source_id=f"S{len(evidence) + 1}",
                document_id=row["document_id"],
                document_name=row["document_name"],
                page=row["page"],
                ordinal=row["ordinal"],
                start_offset=row["start_offset"],
                end_offset=row["start_offset"] + len(text),
                text=text,
                similarity=max(-1.0, min(1.0, float(score))),
            )
        )
    return SearchResult(embedding_model=model, evidence=evidence)
