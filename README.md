# DocuMind AI

Document intelligence and evidence-backed Q&A with a reproducible retrieval-augmented generation (RAG) evaluation harness.

**v1.0 — portfolio release.** Upload PDFs/TXT, research selected documents, save conversations, and inspect exact page-level citations. Evaluate the baseline and advanced retrieval configurations on a frozen synthetic corpus.

## Explore the portfolio demo

The static showcase replays **40 actual held-out question/configuration records**, including answers, retrieved evidence, page citations and measured quality/latency. It accepts no uploads or credentials and makes no live model calls. Build it using `python -m scripts.build_demo --output demo-dist`; see [deployment instructions](docs/deployment.md). The full research workspace remains a private, Docker-based application.

| Project evidence | Verified Phase 6 result |
|---|---:|
| Annotated questions / measured pairs | 50 / 400 |
| Held-out MRR@5 | 0.8333 → 0.8750 (+5% relative) |
| Held-out Recall@5 | 87.5% → 87.5% |
| Retrieval p50 | 19.93 → 31.33 ms |

Synthetic results with hash embeddings/extractive answers, not a general accuracy claim. See [portfolio case study](docs/portfolio.md) and [full report](evaluation/reports/2026-12-19/README.md).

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
- `evaluation/`: frozen annotated dataset, runner, metrics and protocol.
- `docs/`: technical specification, architectural decisions, issue roadmap, verification.
- `.github/`: CI and issue/PR templates.
- `AGENTS.md`, `PLANS.md`: scoped development instructions.

## Design and next steps

Read [technical specification](docs/specification.md), [architecture](docs/architecture.md), [roadmap](PLANS.md), [issue backlog](docs/issues.md), and [verification](docs/verification.md). For Codex, start with [AGENTS.md](AGENTS.md) and [scoped tasks](docs/codex-tasks.md).

Targets: compare chunking, vector-only vs hybrid retrieval and reranking against a 50-question AI-annotated, span-verified synthetic dataset (not independently human reviewed). Report measured Hit@5, Recall@5, MRR, citation accuracy, abstention, latency and cost. Proposed targets are not achievements.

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

The default mode is loopback-only and unauthenticated. Phase 7 adds optional protected workspace tokens, scoped storage and limits; a complete PDF sandbox and reviewed HTTPS perimeter remain prerequisites for public exposure. Upload text is untrusted; never upload confidential material with external embeddings. OCR, tables/figures and broader real-world evaluation are future work. See [ADR-005](docs/decisions/005-ingestion.md) and [verification](docs/verification.md).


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
- Verified quote provenance does not prove relevance, completeness, factual truth or semantic accuracy. Weak-evidence cases abstain; provider/network failures are distinguished from absent evidence. Local mode is unauthenticated; protected token mode requires workspace credentials. Do not expose this development stack to the internet. See [ADR-006](docs/decisions/006-grounded-rag.md).

For a no-cost example upload a TXT file with “Annual leave allowance is 24 days.” and ask “What is the annual leave allowance?” This is an original synthetic example, not a real policy.

## Phase 4 research workspace

The responsive workspace provides multi-file upload (including drag and drop), status and filename filtering, explicit source selection, saved conversations, and an integrated extracted-page citation viewer. On narrow screens, the Library button reveals document/history controls, and a citation opens the source panel.

- PostgreSQL migration 002 adds conversation summaries, ordered turns, and document-scope references. The first successful question creates a conversation; subsequent questions append a turn, including abstentions. Failed requests do not create a turn. Each question independently searches the selected documents; previous questions are not injected into the model.
- `GET /api/v1/conversations?limit=50&offset=0` lists recent conversations; `POST /api/v1/conversations` accepts the existing AskRequest and creates a conversation; `GET /api/v1/conversations/{id}` loads all turns; `POST /api/v1/conversations/{id}/turns` appends; `DELETE /api/v1/conversations/{id}` deletes history only.
- Each conversation supports up to 100 completed Q&A turns with a first-question title, per-turn source scope and full validated answer. Source deletion removes all conversations that used the document (including abstentions) to avoid retaining excerpts or orphan citations. A conversation deletion does not delete source documents. Both operations require confirmation in the UI.
- The viewer displays extracted text, not the rendered original PDF. It checks exact Unicode offsets before highlighting. The original vector baseline and citation validation are unchanged from Phase 3; Phase 5 adds opt-in retrieval configurations.
- History is persisted in PostgreSQL, not browser storage. Phase 7 adds workspace ownership and protected login; default local mode remains loopback-only.

See [ADR-007](docs/decisions/007-workspace.md) and [verification](docs/verification.md).

## Phase 5 — retrieval experiments

The workspace exposes chunking on new uploads and retrieval/reranking on each question. The defaults remain fixed-size chunks, exact vector retrieval and no reranker. Migration 003 backfills existing documents as fixed and adds a PostgreSQL GIN full-text expression index; existing conversation JSON loads with default strategy fields.

| Chunk strategy | Behavior |
|---|---|
| fixed | Original word/punctuation window and overlap, unchanged. |
| sentence | Packs sentence/line units up to the configured size; splits long units, carries bounded preceding context. |
| semantic | Embeds adjacent sentence units, breaks on cosine topic changes below `SEMANTIC_THRESHOLD` (default 0.35) once one quarter of the chunk size is reached, and honors the same size/overlap cap. |

All strategies preserve page boundaries and exact Unicode code-point offsets. Sentence boundaries are heuristic, not linguistic parsing. The default hash provider measures lexical similarity, **not semantic meaning**; semantic mode with OpenAI embeddings requires explicitly configured paid credentials and additional embedding calls. Worker leases are renewed before every batch. Semantic mode caps units at 5000 and all existing ingestion limits remain. Set `CHUNK_STRATEGY`, `CHUNK_SIZE`, `CHUNK_OVERLAP` and `SEMANTIC_THRESHOLD` in the server environment or use `POST /api/v1/documents?chunk_strategy=sentence` with multipart data. Duplicate content still returns the existing document regardless of new strategy. Compare chunking on disposable data/isolated database volumes or delete/re-upload (which deletes linked conversations).

Retrieval parameters, accepted by search, chat and persistent conversation endpoints:

| Parameter | Values/default |
|---|---|
| retrieval_mode | vector (default), keyword, hybrid |
| reranker | none (default), lexical |
| top_k | 1–10, default 5 |
| candidate_pool | 10–100 per channel, default 30; vector/no reranker uses original top_k limit instead |
| rrf_k | 1–100, default 60 |

```sh
curl -X POST http://localhost:8000/api/v1/retrieval/search \
  -H 'Content-Type: application/json' \
  -d '{"question":"What is the annual leave allowance?","document_ids":["DOCUMENT_UUID"],"retrieval_mode":"hybrid","reranker":"lexical","candidate_pool":30,"rrf_k":60,"top_k":5}'
```

- Keyword mode uses PostgreSQL English full-text search (`plainto_tsquery`, stemming, stopwords, AND terms, `ts_rank_cd`), not BM25; no query embedding call. Hybrid independently validates candidates from both channels and combines ranks with RRF: sum of 1/(k + rank), one contribution per unique document/chunk per channel. Keyword-only matches need not pass vector similarity; scope and source-span validation are mandatory for all candidates.
- Lexical reranking scores 80% query-term coverage and 20% ordered-bigram coverage, with stable ties; not a neural cross-encoder. It reranks the candidate pool before selecting top-k. Evidence fields expose cosine similarity, keyword, RRF and reranker scores separately; absent channel scores are null. They are not calibrated probabilities. A hybrid embedding failure is a 503, never silently a different experiment.
- Answers/history record retrieval configuration. Final answer validation and abstention remain in force; no claim of improved accuracy.
- `python scripts/phase5_smoke.py` (with Compose running) compares 12 combinations on one original synthetic development fixture, checking exact evidence rank, scope, persistence, and page spans. Not a held-out evaluation or general benchmark. See the full [Phase 6 evaluation protocol](evaluation/README.md).

See [ADR-008](docs/decisions/008-advanced-retrieval.md).

## Phase 6 evaluation

Reproduce the 50-question benchmark using the [evaluation instructions](evaluation/README.md). The tuning set contains 30 questions and the held-out set 20, with distinct documents. No external models or paid requests are required.

### Measured results (synthetic held-out split)

[Full benchmark report with raw responses and reproduction instructions](evaluation/reports/2026-12-19/README.md). Dev-only selection chose sentence chunking + hybrid RRF + lexical reranking.

| Metric | Fixed vector baseline | Selected hybrid |
|---|---:|---:|
| Hit@5 / Recall@5 | 87.5% | 87.5% |
| MRR@5 | 0.8333 | 0.8750 |
| Answer-key match | 62.5% | 62.5% |
| Grounded key match | 56.25% | 56.25% |
| Citation gold precision | 93.33% | 93.33% |
| Exact citation provenance | 100% (15/15) | 100% (15/15) |
| Negative abstention | 100% (4/4) | 100% (4/4) |
| Retrieval p50 | 19.93 ms | 31.33 ms |

Held-out set: 20 questions (16 answerable, 4 unanswerable), original synthetic documents; lexical hash embeddings and extractive answers. MRR increased by 0.0417 absolute, with no recall or grounded-answer improvement and higher latency. The original production-path defaults are unchanged. This is not a real-world accuracy, semantic model or production performance claim.

## Phase 7 — security and reliability

See the [security runbook](docs/security.md) for token provisioning, login, tenant ownership migration, rate limits, quotas, PDF subprocess controls, request telemetry and remaining deployment prerequisites. The default local mode is intentionally unauthenticated for development; never expose it publicly.
