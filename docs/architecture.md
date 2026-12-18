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
