"""Span-based retrieval and deterministic answer/citation metrics."""

import math
import re
from statistics import mean, median


def covers(candidate: dict, gold: dict) -> bool:
    """A single returned span must fully contain a gold span on the same document/page."""
    return (
        candidate["document"] == gold["document"]
        and candidate["page"] == gold["page"]
        and candidate["start_offset"] <= gold["start_offset"]
        and candidate["end_offset"] >= gold["end_offset"]
    )


def valid_span(span: dict, pages: dict[str, list[str]], text_field: str) -> bool:
    document, page = span.get("document"), span.get("page")
    start, end = span.get("start_offset"), span.get("end_offset")
    if (
        document not in pages
        or type(page) is not int
        or not 1 <= page <= len(pages[document])
    ):
        return False
    text = pages[document][page - 1]
    return (
        type(start) is int
        and type(end) is int
        and 0 <= start < end <= len(text)
        and text[start:end] == span.get(text_field)
    )


def normalize(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def key_matches(key: str, text: str) -> bool:
    # Token boundaries prevent "12 days" matching "112 days".
    return f" {normalize(key)} " in f" {normalize(text)} "


def score(
    question: dict,
    evidence: list[dict],
    answer: dict,
    pages: dict[str, list[str]],
    k: int = 5,
) -> dict:
    if k < 1:
        raise ValueError("k must be positive")
    gold = question["evidence"]
    # Fail closed on provenance rather than scoring corrupt source data as relevant.
    candidates = evidence[:k]
    if any(not valid_span(item, pages, "text") for item in candidates):
        raise ValueError("Retrieval source span mismatch")
    citations = answer["citations"]
    valid_citations = [c for c in citations if valid_span(c, pages, "quote")]
    relevant_citations = [c for c in valid_citations if any(covers(c, g) for g in gold)]
    hits = [{i for i, g in enumerate(gold) if covers(item, g)} for item in candidates]
    retrieved = set().union(*hits)
    cited = {
        i for i, g in enumerate(gold) if any(covers(c, g) for c in valid_citations)
    }
    first = next((i for i, hit in enumerate(hits, 1) if hit), None)
    answerable = question["answerable"]
    abstained = answer["abstained"]
    key_match = (
        (
            not abstained
            and all(
                key_matches(key, answer["answer"]) for key in question["answer_keys"]
            )
        )
        if answerable
        else abstained
    )
    return {
        "answerable": answerable,
        "abstained": abstained,
        "hit_at_k": int(first is not None) if answerable else None,
        "recall_at_k": len(retrieved) / len(gold) if answerable else None,
        "precision_at_k": sum(bool(hit) for hit in hits) / k if answerable else None,
        "reciprocal_rank": 1 / first if first else (0.0 if answerable else None),
        "all_evidence_retrieved": int(len(retrieved) == len(gold))
        if answerable
        else None,
        "answer_key_match": int(key_match),
        "citation_gold_recall": len(cited) / len(gold) if answerable else None,
        "citation_count": len(citations),
        "valid_citations": len(valid_citations),
        "gold_citations": len(relevant_citations),
        "grounded_key_match": int(
            key_match
            and len(cited) == len(gold)
            and len(relevant_citations) == len(citations)
        )
        if answerable
        else int(abstained and not citations),
    }


def ratio(n: int, d: int) -> float | None:
    return n / d if d else None


def percentile(values: list[float], p: float) -> float:
    if not values or not 0 < p <= 1:
        raise ValueError("invalid percentile inputs")
    return sorted(values)[math.ceil(len(values) * p) - 1]


def summarize(rows: list[dict]) -> dict:
    if not rows:
        raise ValueError("empty evaluation run")
    positive = [r for r in rows if r["answerable"]]
    negative = [r for r in rows if not r["answerable"]]

    def avg(field, group):
        return mean(r[field] for r in group) if group else None

    total_citations = sum(r["citation_count"] for r in rows)
    return {
        "questions": len(rows),
        "answerable": len(positive),
        "unanswerable": len(negative),
        "hit_at_5": avg("hit_at_k", positive),
        "recall_at_5": avg("recall_at_k", positive),
        "precision_at_5": avg("precision_at_k", positive),
        "mrr_at_5": avg("reciprocal_rank", positive),
        "all_evidence_retrieved": avg("all_evidence_retrieved", positive),
        "answer_key_match": avg("answer_key_match", positive),
        "grounded_key_match": avg("grounded_key_match", positive),
        "citation_gold_recall": avg("citation_gold_recall", positive),
        "citation_count": total_citations,
        "citation_provenance": ratio(
            sum(r["valid_citations"] for r in rows), total_citations
        ),
        "citation_gold_precision": ratio(
            sum(r["gold_citations"] for r in rows), total_citations
        ),
        "negative_abstention": avg("abstained", negative),
        "positive_false_abstention": avg("abstained", positive),
        "retrieval_p50_ms": median(r["retrieval_ms"] for r in rows),
        "retrieval_p95_ms": percentile([r["retrieval_ms"] for r in rows], 0.95),
        "chat_p50_ms": median(r["chat_ms"] for r in rows),
        "chat_p95_ms": percentile([r["chat_ms"] for r in rows], 0.95),
    }
