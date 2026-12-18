"""Pure ranking functions; scores are not calibrated confidence."""

import re
from collections.abc import Iterable
from uuid import UUID

from app.rag.models import Evidence

Key = tuple[UUID, int]


def key(item: Evidence) -> Key:
    return item.document_id, item.ordinal


def reciprocal_rank_fusion(lists: Iterable[list[Evidence]], k: int) -> list[Evidence]:
    if k < 1:
        raise ValueError("RRF k must be positive")
    combined: dict[Key, Evidence] = {}
    scores: dict[Key, float] = {}
    for items in lists:
        seen = set()
        rank = 0
        for item in items:
            identity = key(item)
            if identity in seen:
                continue
            seen.add(identity)
            rank += 1
            scores[identity] = scores.get(identity, 0.0) + 1 / (k + rank)
            if identity in combined:
                original = combined[identity]
                combined[identity] = original.model_copy(
                    update={
                        "similarity": original.similarity
                        if original.similarity is not None
                        else item.similarity,
                        "keyword_score": original.keyword_score
                        if original.keyword_score is not None
                        else item.keyword_score,
                    }
                )
            else:
                combined[identity] = item
    ordered = sorted(scores, key=lambda identity: (-scores[identity], identity))
    return [
        combined[identity].model_copy(
            update={"rrf_score": scores[identity], "ranking_score": scores[identity]}
        )
        for identity in ordered
    ]


def lexical_score(question: str, text: str) -> float:
    # Keep meaningful alphanumeric terms; use ordered bigrams as a phrase signal.
    stop = {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "the",
        "to",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "does",
        "do",
    }

    def tokens(value: str) -> list[str]:
        return [word for word in re.findall(r"\w+", value.casefold()) if word not in stop]

    q, t = tokens(question), tokens(text)
    terms = set(q)
    if not terms:
        return 0.0
    coverage = len(terms & set(t)) / len(terms)
    pairs = set(zip(q, q[1:]))
    phrase = len(pairs & set(zip(t, t[1:]))) / len(pairs) if pairs else coverage
    return 0.8 * coverage + 0.2 * phrase


def rerank(question: str, items: list[Evidence]) -> list[Evidence]:
    scored = []
    for item in items:
        score = lexical_score(question, item.text)
        scored.append(item.model_copy(update={"rerank_score": score, "ranking_score": score}))
    # Stable sort preserves candidate order for equal reranker scores.
    return sorted(scored, key=lambda item: -item.rerank_score)
