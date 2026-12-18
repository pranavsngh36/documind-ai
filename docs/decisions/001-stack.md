# ADR-001: Modular monolith and typed web stack
Status: accepted for Phase 1.
Context: time-to-MVP matters, but interview depth requires transparent code.
Decision: Next.js/TypeScript + Python FastAPI, Compose local environment, pinned dependencies and CI. Use React server rendering for status. Standard API boundaries; no orchestration framework for core RAG initially.
Alternatives: Streamlit (faster but less full-stack depth); Java backend (good prior experience, Python AI ecosystem simpler); microservices (unnecessary overhead).
Consequences: two dependency ecosystems, separate runtime checks. Clear frontend/backend boundaries, no production claims.
