"""Docker CI integration test; no API key or third-party content required."""
import json
import subprocess
import time
import urllib.error
import urllib.request
import uuid

from pdf_fixture import make_pdf

API = "http://127.0.0.1:8000/api/v1/documents"
WEB = "http://127.0.0.1:3000/api/documents"


def request(url, method="GET", data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def upload(name, content, url=API):
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
            f"filename=\"{name}\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode()
    body += content + f"\r\n--{boundary}--\r\n".encode()
    return request(url, "POST", body, {"Content-Type": f"multipart/form-data; boundary={boundary}"})


def wait_state(doc_id, status):
    deadline = time.monotonic() + 75
    while time.monotonic() < deadline:
        code, data = request(f"{API}/{doc_id}")
        assert code == 200
        if data["status"] == status:
            return data
        if data["status"] in ("ready", "failed"):
            raise AssertionError(f"expected {status}, got {data['status']}: {data['error_code']}")
        time.sleep(1)
    raise AssertionError(f"timed out waiting for {status}")


def backend_python(source, *args):
    subprocess.run(
        ["docker", "compose", "exec", "-T", "backend", "python", "-c", source, *args],
        check=True,
    )


def main():
    # Generated 100-page PDF through the frontend proxy, then duplicate via API.
    pdf = make_pdf()
    start = time.monotonic()
    code, response = upload("original-fixture-100.pdf", pdf, WEB)
    assert code == 202, (code, response)
    doc = response["document"]
    doc_id = doc["id"]
    assert response["duplicate"] is False
    code, duplicate = upload("same-content.pdf", pdf)
    assert code == 200 and duplicate["duplicate"] and duplicate["document"]["id"] == doc_id
    ready = wait_state(doc_id, "ready")
    assert ready["page_count"] == ready["chunk_count"] == 100
    assert ready["embedding_model"] == "hash-words-v1"
    print(f"100-page PDF indexed: 100 chunks in {time.monotonic()-start:.2f}s (smoke wall time)")
    backend_python("""
import sys
from app.core.config import Settings
from app.ingestion.db import connect
with connect(Settings()) as c:
    r=c.execute('''SELECT count(*) AS n, min(vector_dims(embedding)) AS dims,
      bool_and(substring(p.text_content from k.start_offset+1 for k.end_offset-k.start_offset)
        = k.text_content) AS spans FROM document_chunks k JOIN document_pages p
        USING(document_id,page) WHERE k.document_id=%s''',(sys.argv[1],)).fetchone()
    assert r == {'n': 100, 'dims': 1536, 'spans': True}, r
    print('SQL verified 100 stored vectors, dimensions=1536, exact page spans')
""", doc_id)
    code, docs = request(WEB)
    assert code == 200 and any(item["id"] == doc_id for item in docs)
    assert upload("bad.txt", b"")[0] == 400
    code, invalid = upload("invalid.pdf", b"%PDF-1.4\ncorrupt")
    assert code == 202
    invalid_id = invalid["document"]["id"]
    assert wait_state(invalid_id, "failed")["error_code"] == "invalid_pdf"
    code, blank = upload("scanned.pdf", make_pdf(1, blank=True))
    assert code == 202
    blank_id = blank["document"]["id"]
    assert wait_state(blank_id, "failed")["error_code"] == "no_extractable_text"
    # Interrupted worker: durable job remains, claim fencing prevents old worker updates.
    subprocess.run(["docker", "compose", "stop", "worker"], check=True)
    try:
        code, retry = upload("retry.txt", b"durable job recovery and original text fixture")
        assert code == 202
        retry_id = retry["document"]["id"]
        backend_python("""
import sys
from app.core.config import Settings
from app.ingestion import repository as r
from app.ingestion.db import connect
s=Settings()
first=r.claim(s)
assert str(first['id']) == sys.argv[1]
with connect(s) as c:
    c.execute("UPDATE documents SET lease_until=now()-interval '1 second' WHERE id=%s", (first['id'],))
second=r.claim(s)
assert second['id']==first['id'] and second['claim_id']!=first['claim_id']
assert second['attempts']==2 and not r.fail(s,first,'stale',False)
assert not r.complete(s,first,[],[],[])
assert r.fail(s,second,'simulated_transient',True)
print('Expired lease recovered, stale claim fenced, transient error requeued')
""", retry_id)
    finally:
        subprocess.run(["docker", "compose", "start", "worker"], check=True)
    resumed = wait_state(retry_id, "ready")
    assert resumed["attempts"] == 3 and resumed["chunk_count"] == 1
    for item_id in (doc_id, invalid_id, blank_id, retry_id):
        assert request(f"{API}/{item_id}", "DELETE")[0] == 204
        assert request(f"{API}/{item_id}")[0] == 404
    backend_python("""
import sys
from app.core.config import Settings
from app.ingestion.db import connect
with connect(Settings()) as c:
    for table in ('document_pages','document_chunks'):
        assert c.execute(f'SELECT count(*) AS n FROM {table} WHERE document_id=%s',(sys.argv[1],)).fetchone()['n']==0
print('Cascading deletion verified')
""", doc_id)
    print("Phase 2 HTTP, worker recovery, pgvector, provenance and deletion smoke passed.")


if __name__ == "__main__":
    main()
