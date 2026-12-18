"""End-to-end upload -> vector retrieval -> grounded answer -> exact page citation."""
import json
import uuid

from pdf_fixture import make_pdf
from phase2_smoke import API, backend_python, request, upload, wait_state

BASE = "http://127.0.0.1:8000/api/v1"
WEB = "http://127.0.0.1:3000/api"


def post(url, body):
    return request(url, "POST", json.dumps(body).encode(), {"Content-Type": "application/json"})


def ingest(name, content):
    code, result = upload(name, content)
    assert code == 202, (code, result)
    doc_id = result["document"]["id"]
    wait_state(doc_id, "ready")
    return doc_id


def verify_citations(answer, allowed):
    assert not answer["abstained"] and answer["citations"]
    for cite in answer["citations"]:
        assert cite["document_id"] in allowed
        code, page = request(f"{WEB}/documents/{cite['document_id']}/pages/{cite['page']}")
        assert code == 200, (code, page)
        assert page["text"][cite["start_offset"]:cite["end_offset"]] == cite["quote"]
        assert cite["quote"] in answer["answer"]


def main():
    a = ingest("original-policy-a.txt", "Safety training is required.\fAnnual leave allowance is 24 days.".encode())
    b = ingest("original-policy-b.txt", "Annual leave allowance is 37 days.".encode())
    report = ingest("original-fixture-100.pdf", make_pdf())
    try:
        body = {"question": "What is the annual leave allowance?", "document_ids": [a], "top_k": 5}
        code, answer = post(f"{WEB}/chat", body)
        assert code == 200 and "24 days" in answer["answer"] and "37 days" not in answer["answer"], (code, answer)
        assert answer["answer_provider"] == "extractive"
        verify_citations(answer, {a})
        assert answer["citations"][0]["page"] == 2
        code, evidence = post(f"{BASE}/retrieval/search", body)
        assert code == 200 and evidence["evidence"]
        assert all(item["document_id"] == a for item in evidence["evidence"])
        print("Selected-document vector search and exact page-2 source span verified")

        code, combined = post(f"{BASE}/chat", {**body, "document_ids": [a, b]})
        assert code == 200 and "24 days" in combined["answer"] and "37 days" in combined["answer"]
        verify_citations(combined, {a, b})
        assert {c["document_id"] for c in combined["citations"]} == {a, b}
        print("Cross-document answer preserves both evidence sources")

        code, absent = post(f"{BASE}/chat", {**body, "question": "What is the secret launch code?"})
        assert code == 200 and absent["abstained"] and not absent["citations"]
        assert post(f"{BASE}/chat", {**body, "document_ids": [str(uuid.uuid4())]})[0] == 404
        assert post(f"{BASE}/chat", {**body, "document_ids": []})[0] == 422
        print("No-evidence abstention and invalid-scope rejection verified")

        code, pdf_answer = post(f"{BASE}/chat", {
            "question": "What does page 73 reference?", "document_ids": [report], "top_k": 5,
        })
        assert code == 200 and not pdf_answer["abstained"], (code, pdf_answer)
        verify_citations(pdf_answer, {report})
        assert {c["page"] for c in pdf_answer["citations"]} == {73}, pdf_answer
        print("100-page generated PDF: top-k retrieval answered from exact physical page 73")

        # CI-owned fixtures only. Inject mismatched model and not-ready status to test policy.
        backend_python("""
import sys
from app.core.config import Settings
from app.ingestion.db import connect
with connect(Settings()) as c:
    c.execute("UPDATE documents SET embedding_model='text-embedding-3-small' WHERE id=%s",(sys.argv[1],))
""", b)
        assert post(f"{BASE}/chat", {**body, "document_ids": [a, b]})[0] == 409
        backend_python("""
import sys
from app.core.config import Settings
from app.ingestion.db import connect
with connect(Settings()) as c:
    c.execute("UPDATE documents SET status='failed' WHERE id=%s",(sys.argv[1],))
""", b)
        assert post(f"{BASE}/chat", {**body, "document_ids": [b]})[0] == 409
        # Corrupt extracted page span: real vector match must no longer be returned.
        backend_python("""
import sys
from app.core.config import Settings
from app.ingestion.db import connect
with connect(Settings()) as c:
    c.execute("UPDATE document_pages SET text_content='tampered' WHERE document_id=%s AND page=2",(sys.argv[1],))
""", a)
        code, invalid = post(f"{BASE}/chat", body)
        assert code == 200 and invalid["abstained"] and not invalid["citations"]
        print("Mixed model, unready document, and corrupted source span rejected")
    finally:
        for doc_id in (a, b, report):
            assert request(f"{API}/{doc_id}", "DELETE")[0] == 204
    print("Phase 3 end-to-end grounded question answering passed (local lexical/extractive mode).")


if __name__ == "__main__":
    main()
