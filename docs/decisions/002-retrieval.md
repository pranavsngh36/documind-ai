# ADR-002: PostgreSQL + pgvector for retrieval
Status: accepted as foundation; retrieval details planned.
Decision: PostgreSQL 16 with vector extension, full-text search planned, cosine vector baseline, RRF hybrid and optional cross-encoder after benchmark. Persist source spans and embedding configuration; begin exact search until index tradeoffs can be measured.
Alternatives: separate vector store (more infra), managed vector-only provider (less transparent and possible cost).
Consequences: transactionally consistent metadata and source ownership, but index tuning and dimensionality migrations needed. No vector content in Phase 1.
