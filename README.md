# DocuMind AI

Document intelligence and evidence-backed Q&A with a reproducible retrieval-augmented generation (RAG) evaluation harness.

**v0.4.0 — Phase 4: document research workspace.** Upload PDFs/TXT, research selected documents, save conversations, and inspect exact page-level citations. No benchmark quality claims yet.

## Quick start

Prerequisites: Docker Engine/Desktop with Compose v2. No OpenAI API key required for the default local lexical embedding provider.

```sh
cp .env.example .env
docker compose up --build --wait
```

- UI: http://localhost:3000
- API liveness: http://localhost:8000/api/v1/health
- Readiness (PostgreSQL + vector extension + Redis): http://localhost:8000/api/v1/ready
- Interactive API docs: http://localhost:8000/docs

Stop with `docker compose down`. The database volume persists. Do not use default development credentials in production. Ports are bound only to loopback; database and Redis are internal.

## Native development

Python 3.12 and Node 22 recommended. Run each service from its own directory.

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
pytest -q --cov=app --cov-report=term-missing
python -m app.ingestion.db
# In a separate terminal with the same environment: python -m app.ingestion.worker
uvicorn app.main:app --reload
```

```sh
cd frontend
npm ci
npm run lint
npm run typecheck
npm run build
npm run dev
```

Native API readiness requires reachable PostgreSQL with pgvector installed and Redis. Set POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, REDIS_URL as appropriate. Set the frontend server-side API_BASE_URL if not localhost:8000. Liveness works independently of those services.

## Structure

- `frontend/`: Next.js App Router with strict TypeScript.
- `backend/`: FastAPI, typed settings, dependency checks, tests.
- `infrastructure/`: initial pgvector bootstrap.
- `evaluation/`: evaluation design (future experiments).
- `docs/`: technical specification, architectural decisions, issue roadmap, verification.
- `.github/`: CI and issue/PR templates.
- `AGENTS.md`, `PLANS.md`: scoped development instructions.

## Design and next steps

Read [technical specification](docs/specification.md), [architecture](docs/architecture.md), [roadmap](PLANS.md), [issue backlog](docs/issues.md), and [verification](docs/verification.md). For Codex, start with [AGENTS.md](AGENTS.md) and [scoped tasks](docs/codex-tasks.md).

Targets: compare chunking, vector-only vs hybrid retrieval and reranking against a human-verified 50-question dataset. Report measured Hit@5, Recall@5, MRR, citation accuracy, abstention, latency and cost. Proposed targets are not achievements.

## Phase 2 ingestion

Open the local workspace at http://localhost:3000, select a PDF/TXT file and upload. The API returns 202 queued, or 200 with the existing record when the SHA-256 content hash matches. The worker updates queued/processing/ready/failed states. A ready record has persisted pages, chunks and 1536-dimensional vectors.

```sh
curl -F file=@example.pdf http://localhost:8000/api/v1/documents
curl http://localhost:8000/api/v1/documents
# GET /api/v1/documents/{id} for status; DELETE for cascading removal.
```

- Input limit 25 MiB, 300 pages, 2 million extracted characters, 2500 chunks. Text PDF and UTF-8 TXT only; blank/scanned/encrypted PDFs fail with a sanitized error code.
- Fixed-size chunks default to 500 word/punctuation units with 100 overlap; these are not exact model tokens. Chunks retain 1-based physical page numbers and Unicode character offsets into extracted text.
- PostgreSQL stores original bytes, pages, durable claim state and vector(1536) rows. Redis wakes the separate worker; database polling recovers lost notifications. Lease fencing prevents an expired worker writing results. Jobs retry transient failures up to three attempts.
- Default `EMBEDDING_PROVIDER=hash` uses normalized deterministic lexical hash vectors, **not semantic embeddings**. No paid calls. Optional `EMBEDDING_PROVIDER=openai` with your own `OPENAI_API_KEY` enables `text-embedding-3-small`, 1536-dimension, billed calls that send text chunks to OpenAI. It has mocked tests, not live API verification; delete/re-upload documents when changing provider. Never mix embedding models in a retrieval run.
- Settings are snapshotted per uploaded document; identical content returns the existing record. To reindex with new configuration, delete and upload again.

The application is a loopback-only, single-workspace development release. Authentication/tenant isolation and a production-grade PDF sandbox, quotas and limits are required before exposing it publicly. Upload text is untrusted; never upload confidential material with external embeddings. OCR, tables/figures, semantic chunking, hybrid retrieval and evaluation are future work. See [ADR-005](docs/decisions/005-ingestion.md) and [verification](docs/verification.md).


## Phase 3 grounded Q&A

Select one or more ready documents in the local question workspace and ask a question. The result includes numbered citations; click one to inspect its extracted source page with the exact quote highlighted.

```sh
# Replace DOCUMENT_UUID with a ready document ID from GET /api/v1/documents.
curl -X POST http://localhost:8000/api/v1/chat \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is the annual leave allowance?","document_ids":["DOCUMENT_UUID"],"top_k":5}'
```

- `POST /api/v1/retrieval/search` uses the same request body and returns ranked source chunks with cosine similarity. Both endpoints require explicit ready document IDs (1–20); they reject mixed embedding models, unknown IDs and unready records. Top-k is 1–10.
- `POST /api/v1/chat` returns answer, claims, page-level citations, abstention reason and model/provider labels. `GET /api/v1/documents/{id}/pages/{page}` returns original extracted page text. Quotes are checked against real page spans, with server-computed one-based pages and Unicode code-point offsets.
- Default `ANSWER_PROVIDER=extractive` returns directly quoted matching sentences, no API key, no invented paraphrase. It is a conservative lexical baseline, not a full conversational LLM. `RETRIEVAL_MIN_SIMILARITY=0.15` is an uncalibrated threshold.
- Optional `ANSWER_PROVIDER=openai` with `OPENAI_API_KEY` uses structured excerpt selection (default `OPENAI_ANSWER_MODEL=gpt-5-mini`). This sends the question and bounded retrieved text to OpenAI and is billed. Both modes reject any answer claim that differs from its exact cited quote. Adapter tested with mocks only, not a live API. To use semantic query embeddings, ingest documents with `EMBEDDING_PROVIDER=openai`; existing hash-model documents continue using matching lexical embeddings.
- Verified quote provenance does not prove relevance, completeness, factual truth or semantic accuracy. Weak-evidence cases abstain; provider/network failures are distinguished from absent evidence. The local-only app does not enforce authentication or tenant isolation; do not expose to the internet. See [ADR-006](docs/decisions/006-grounded-rag.md).

For a no-cost example upload a TXT file with “Annual leave allowance is 24 days.” and ask “What is the annual leave allowance?” This is an original synthetic example, not a real policy.

## Phase 4 research workspace

The responsive workspace provides multi-file upload (including drag and drop), status and filename filtering, explicit source selection, saved conversations, and an integrated extracted-page citation viewer. On narrow screens, the Library button reveals document/history controls, and a citation opens the source panel.

- PostgreSQL migration 002 adds conversation summaries, ordered turns, and document-scope references. The first successful question creates a conversation; subsequent questions append a turn, including abstentions. Failed requests do not create a turn. Each question independently searches the selected documents; previous questions are not injected into the model.
- `GET /api/v1/conversations?limit=50&offset=0` lists recent conversations; `POST /api/v1/conversations` accepts the existing AskRequest and creates a conversation; `GET /api/v1/conversations/{id}` loads all turns; `POST /api/v1/conversations/{id}/turns` appends; `DELETE /api/v1/conversations/{id}` deletes history only.
- Each conversation supports up to 100 completed Q&A turns with a first-question title, per-turn source scope and full validated answer. Source deletion removes all conversations that used the document (including abstentions) to avoid retaining excerpts or orphan citations. A conversation deletion does not delete source documents. Both operations require confirmation in the UI.
- The viewer displays extracted text, not the rendered original PDF. It checks exact Unicode offsets before highlighting. Scope and retrieval policies are unchanged from Phase 3.
- This is not an authenticated multi-user service. History is persisted in the local PostgreSQL volume, not browser storage. Do not expose publicly; Phase 7 addresses authentication and isolation.

See [ADR-007](docs/decisions/007-workspace.md) and [verification](docs/verification.md).
