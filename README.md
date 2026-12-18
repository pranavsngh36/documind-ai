# DocuMind AI

Document intelligence and evidence-backed Q&A with a reproducible retrieval-augmented generation (RAG) evaluation harness.

**v0.1.0 — Phase 1: engineering foundation.** No upload, embeddings, search, AI answers, or benchmark results yet.

## Quick start

Prerequisites: Docker Engine/Desktop with Compose v2. No OpenAI API key required in Phase 1.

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

Phase 1 is not a production deployment. Authentication, document isolation, ingestion, retrieval, generation and evaluation are future work.
