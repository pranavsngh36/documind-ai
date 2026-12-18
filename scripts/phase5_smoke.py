"""Compare three chunking/ranking configurations on a synthetic development fixture."""
import json
from pathlib import Path
from uuid import uuid4

from phase2_smoke import API, WEB, backend_python, request, upload, wait_state
from phase3_smoke import BASE, post, verify_citations

FIXTURE = (
    "Apple fruit orchard sweet harvest. " * 30
    + "Planet galaxy orbit stars telescope. " * 30
    + "\fTravel reimbursement is 82 credits.\n\n📘 Research policy."
).encode()
QUESTION = "What is the travel reimbursement?"


def main():
    comparison = []
    for strategy in ("fixed", "sentence", "semantic"):
        code, result = upload("phase5-fixture.txt", FIXTURE, WEB + "?chunk_strategy=" + strategy)
        assert code == 202, (code, result)
        doc = result["document"]["id"]
        try:
            ready = wait_state(doc, "ready")
            assert ready["chunk_strategy"] == strategy
            backend_python("""
import sys
from app.core.config import Settings
from app.ingestion.db import connect
with connect(Settings()) as c:
    r = c.execute('''SELECT count(*) AS n, bool_and(substring(p.text_content from
      k.start_offset+1 for k.end_offset-k.start_offset)=k.text_content) AS spans
      FROM document_chunks k JOIN document_pages p USING(document_id,page)
      WHERE k.document_id=%s''', (sys.argv[1],)).fetchone()
    assert r['n'] == int(sys.argv[2]) and r['spans'], r
""", doc, str(ready["chunk_count"]))
            # Same bytes continue to deduplicate, including a different strategy request.
            code, duplicate = upload("same.txt", FIXTURE, API + "?chunk_strategy=semantic")
            assert code == 200 and duplicate["document"]["id"] == doc
            body = {"question": QUESTION, "document_ids": [doc], "top_k": 5}
            code, baseline = post(BASE + "/retrieval/search", body)
            assert code == 200 and baseline["retrieval_mode"] == "vector"
            assert baseline["evidence"] and baseline["evidence"][0]["similarity"] is not None
            for mode, reranker in (("vector", "none"), ("keyword", "none"),
                                   ("hybrid", "none"), ("hybrid", "lexical")):
                query = {**body, "retrieval_mode": mode, "reranker": reranker}
                code, result = post(BASE + "/retrieval/search", query)
                assert code == 200, (code, result)
                evidence = result["evidence"]
                assert evidence and all(e["document_id"] == doc for e in evidence)
                assert len({(e["document_id"], e["ordinal"]) for e in evidence}) == len(evidence)
                if mode == "keyword":
                    assert all(e["similarity"] is None and e["keyword_score"] > 0 for e in evidence)
                if mode == "hybrid":
                    assert evidence[0]["rrf_score"] > 0
                    if reranker == "lexical":
                        assert all(e["rerank_score"] is not None for e in evidence)
                code, answer = post(BASE + "/chat", query)
                assert code == 200 and "82 credits" in answer["answer"], (code, answer)
                assert answer["retrieval_mode"] == mode and answer["reranker"] == reranker
                verify_citations(answer, {doc})
                rank = next(i for i, e in enumerate(evidence, 1) if e["page"] == 2
                            and "Travel reimbursement is 82 credits." in e["text"])
                comparison.append({"chunk_strategy": strategy, "chunks": ready["chunk_count"],
                                   "retrieval": mode, "reranker": reranker, "evidence_rank": rank})
            assert post(BASE + "/retrieval/search", body)[1] == baseline
            code, absent = post(BASE + "/chat", {**body, "retrieval_mode": "hybrid",
                                   "reranker": "lexical", "question": "Secret submarine launch code?"})
            assert code == 200 and absent["abstained"] and not absent["citations"]
            assert post(BASE + "/retrieval/search", {**body, "retrieval_mode": "hybrid",
                        "document_ids": [str(uuid4())]})[0] == 404
            code, conversation = post("http://127.0.0.1:3000/api/conversations",
                                      {**body, "retrieval_mode": "hybrid", "reranker": "lexical"})
            assert code == 201 and conversation["turns"][0]["result"]["reranker"] == "lexical"
            assert conversation["turns"][0]["result"]["retrieval_mode"] == "hybrid"
        finally:
            assert request(f"{API}/{doc}", "DELETE")[0] == 204
    assert len(comparison) == 12
    path = Path("phase5-artifacts")
    path.mkdir(exist_ok=True)
    (path / "synthetic-comparison.json").write_text(json.dumps(comparison, indent=2) + "\n")
    print("Phase 5 verified all 12 synthetic configurations, unchanged vector baseline, "
          "source scope, page spans, citation validation, abstention, deduplication and persistence.")
    print(json.dumps(comparison))


if __name__ == "__main__":
    main()
