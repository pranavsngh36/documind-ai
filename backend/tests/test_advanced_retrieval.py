import math
import re
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.ingestion.chunking import advanced_chunks, cosine
from app.ingestion.embeddings import HashEmbedding
from app.ingestion.extract import IngestionError, Page, chunk_pages
from app.main import app
from app.rag import repository, retrieval
from app.rag.generation import build_answer
from app.rag.models import AskRequest, Evidence
from app.rag.ranking import lexical_score, reciprocal_rank_fusion, rerank


@pytest.mark.parametrize("strategy", ["fixed", "sentence", "semantic"])
def test_chunks_preserve_unicode_and_all_tokens(strategy):
    pages = [
        Page(1, "  café. 🌿 " + "word " * 40 + "\nAnother topic. Final sentence. "),
        Page(2, "\n\t"),
        Page(3, "你好 world. More words."),
    ]
    chunks = advanced_chunks(pages, 12, 3, strategy, embed=HashEmbedding().embed)
    assert [c.ordinal for c in chunks] == list(range(len(chunks)))
    for chunk in chunks:
        text = pages[chunk.page - 1].text
        assert text[chunk.start : chunk.end] == chunk.text
        assert len(re.findall(r"\w+|[^\w\s]", chunk.text)) <= 12
    for page in pages:
        for token in re.finditer(r"\w+|[^\w\s]", page.text):
            assert any(
                c.page == page.number and c.start <= token.start() and c.end >= token.end()
                for c in chunks
            )
    if strategy == "fixed":
        assert chunks == chunk_pages(pages, 12, 3)


def test_semantic_change_breaks_under_hard_limit():
    pages = [
        Page(
            1,
            "Apple fruit orchard sweet. Apple fruit orchard sweet. "
            "Planet orbit galaxy stars. Planet orbit galaxy stars.",
        )
    ]
    fixed = advanced_chunks(pages, 32, 0, "fixed")
    sentence = advanced_chunks(pages, 32, 0, "sentence")
    advanced = advanced_chunks(pages, 32, 0, "semantic", 0.5, HashEmbedding().embed)
    assert len(fixed) == len(sentence) == 1
    assert len(advanced) == 2
    assert advanced[1].text.startswith("Planet")
    assert cosine([1.0, 0.0], [0.0, 1.0]) == 0
    assert cosine([0.0, 0.0], [0.0, 1.0]) == 0


def test_semantic_limits_and_configuration():
    with pytest.raises(ValueError):
        advanced_chunks([Page(1, "text")], 32, 0, "semantic")
    with pytest.raises(ValueError):
        advanced_chunks([], 32, 32, "sentence")
    with pytest.raises(IngestionError, match="semantic_unit_limit"):
        advanced_chunks([Page(1, "a. " * 5001)], 32, 0, "semantic", embed=lambda _: [])
    with pytest.raises(IngestionError, match="chunk_limit"):
        advanced_chunks([Page(1, "a" * 12001)], 32, 0, "semantic", embed=lambda _: [])


def evidence(doc, ordinal, text="Annual leave allowance is 24 days.", **extra):
    return Evidence(
        source_id="S1",
        document_id=doc,
        document_name="test.txt",
        page=1,
        ordinal=ordinal,
        start_offset=0,
        end_offset=len(text),
        text=text,
        **extra,
    )


def test_rrf_dedup_and_exact_formula():
    doc = uuid4()
    a, b, c = [evidence(doc, i, similarity=0.8) for i in range(3)]
    match = b.model_copy(update={"similarity": None, "keyword_score": 0.4})
    ranked = reciprocal_rank_fusion([[a, b, b], [match, c]], 60)
    assert [e.ordinal for e in ranked] == [1, 0, 2]
    assert ranked[0].rrf_score == pytest.approx(1 / 61 + 1 / 62)
    assert ranked[0].keyword_score == 0.4 and ranked[0].similarity == 0.8
    assert reciprocal_rank_fusion([[], []], 60) == []
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], 0)


def test_lexical_rerank_phrase_and_stable_ties():
    doc = uuid4()
    a = evidence(doc, 0, "Allowance for annual leave.")
    b = evidence(doc, 1, "Annual leave allowance.")
    c = evidence(doc, 2, b.text)
    assert [e.ordinal for e in rerank("annual leave allowance", [a, b, c])] == [1, 2, 0]
    assert lexical_score("the", b.text) == 0
    assert lexical_score("annual", b.text) == 1


def row(item, **scores):
    return {**item.model_dump(), "page_span": item.text, **scores}


@pytest.mark.parametrize("mode", ["keyword", "hybrid", "vector"])
def test_pipeline_modes_scope_and_generation(monkeypatch, mode):
    doc = uuid4()
    a = evidence(doc, 0)
    b = evidence(doc, 1, "Unrelated data about fruit.")
    monkeypatch.setattr(
        repository,
        "documents",
        lambda *_: [{"id": doc, "status": "ready", "embedding_model": "hash-words-v1"}],
    )
    nearest = MagicMock(return_value=[row(b, similarity=0.91), row(a, similarity=0.8)])
    keywords = MagicMock(
        return_value=[
            row(a, keyword_score=0.5),
            row(evidence(uuid4(), 2), keyword_score=0.8),
            {**row(b, keyword_score=0.3), "page_span": "tampered"},
            row(b, keyword_score=math.nan),
        ]
    )
    monkeypatch.setattr(repository, "nearest", nearest)
    monkeypatch.setattr(repository, "keyword", keywords)
    req = AskRequest(
        question="What is the annual leave allowance?",
        document_ids=[doc],
        retrieval_mode=mode,
        reranker="lexical",
        top_k=1,
    )
    result = retrieval.search(Settings(), req)
    assert result.evidence[0].ordinal == 0
    assert result.evidence[0].source_id == "S1"
    assert result.evidence[0].rerank_score == 1
    assert nearest.called == (mode != "keyword")
    assert keywords.called == (mode != "vector")
    if mode == "keyword":
        assert result.evidence[0].similarity is None
    if mode == "hybrid":
        assert result.evidence[0].rrf_score is not None
    answer = build_answer(Settings(), req.question, result)
    assert answer.citations[0].quote == a.text
    assert answer.retrieval_mode == mode and answer.reranker == "lexical"


def test_keyword_no_provider_calls(monkeypatch):
    doc = uuid4()
    monkeypatch.setattr(
        repository,
        "documents",
        lambda *_: [{"id": doc, "status": "ready", "embedding_model": "text-embedding-3-small"}],
    )
    monkeypatch.setattr(repository, "keyword", lambda *_: [])
    provider = MagicMock(side_effect=AssertionError("must not embed"))
    monkeypatch.setattr(retrieval, "provider_for", provider)
    result = retrieval.search(
        Settings(), AskRequest(question="unknown", document_ids=[doc], retrieval_mode="keyword")
    )
    assert not result.evidence and not provider.called


@pytest.mark.parametrize(
    "extra", [{"retrieval_mode": "bad"}, {"reranker": "bad"}, {"candidate_pool": 101}, {"rrf_k": 0}]
)
def test_api_invalid_configuration(extra):
    response = TestClient(app).post(
        "/api/v1/retrieval/search",
        json={"question": "test", "document_ids": [str(uuid4())], **extra},
    )
    assert response.status_code == 422
