# DocuMind AI

Document intelligence and evidence-backed Q&A with a reproducible retrieval-augmented generation (RAG) evaluation harness.

**v0.2.0 — Phase 2: asynchronous document ingestion.** Upload text PDFs or UTF-8 TXT, monitor jobs, and persist page-aware chunks and vectors. No retrieval, AI answers or benchmark results yet.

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

Phase 2 is a loopback-only, single-workspace development release. Authentication/tenant isolation and a production-grade PDF sandbox, quotas and limits are required before exposing it publicly. Upload text is untrusted; never upload confidential material with external embeddings. OCR, tables/figures, semantic chunking, retrieval, generation and evaluation are future work. See [ADR-005](docs/decisions/005-ingestion.md) and [verification](docs/verification.md).
