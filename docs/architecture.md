# Architecture

```mermaid
flowchart LR
  U[Browser] --> F[Next.js server]
  F --> A[FastAPI]
  A --> P[(PostgreSQL + pgvector)]
  A --> R[(Redis)]
```

Above is Phase 1: browser -> server-rendered status -> FastAPI liveness/readiness -> dependency checks. Database and Redis are private Compose network services; only frontend and API are loopback-exposed. No LLM/API key required.

## Future architecture
```mermaid
flowchart TD
  U[Document workspace] --> A[FastAPI authorization + validation]
  A --> S[Object storage]
  A --> Q[Redis job queue]
  Q --> W[Ingestion worker]
  S --> W
  W --> C[Page extraction + chunking]
  C --> E[Embedding provider]
  E --> P[(PostgreSQL vector + text)]
  A --> T[Query retrieval]
  T --> P
  T --> H[Hybrid fusion + reranker]
  H --> G[Grounded LLM]
  G --> V[Citation / abstention validation]
  V --> U
  T --> M[Evaluation + metrics]
  V --> M
```

Use modular monolith with separate process for future worker, not microservices. API/services/core implement only health for now; add ingestion, retrieval, generation and workers upon their respective milestones. Liveness does not depend on infrastructure; readiness does. Browser calls server-rendered Next.js, which accesses internal API. Use separate production settings and migration tooling in later phases.

## Decisions
- [ADR-001 stack](decisions/001-stack.md)
- [ADR-002 retrieval/storage](decisions/002-retrieval.md)
- [ADR-003 background jobs and security](decisions/003-security.md)
- [ADR-004 evaluation](decisions/004-evaluation.md)

## Phase 2 ingestion (implemented)

Browser uploads through Next.js same-origin proxy or loopback FastAPI. PostgreSQL atomically inserts source bytes + queued job, keyed by SHA-256. Redis wakes the worker, which claims jobs by a lease and unique token. The worker extracts pages, splits deterministic overlapping chunks, embeds batches of 16, and atomically persists pages, chunks and vectors before marking ready. Lease expiry, bounded retries and token checks prevent stale writes. Deleting a record cascades to all indexed content. See ADR-005 for limits and tradeoffs.

## Phase 3 baseline retrieval (implemented)

Explicit ready-document scope → matching query embedding provider → exact pgvector cosine search → threshold and page-span validation → extractive generator (or optional structured OpenAI excerpt selector) → strict source/quote validation → answer with numbered citations or abstention. Next.js previews the referenced extracted page. No freeform synthesis, authentication or persistent conversation. See ADR-006.
