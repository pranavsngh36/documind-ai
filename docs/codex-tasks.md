# Scoped Codex workflow

Use Codex CLI or https://chatgpt.com/codex after connecting the intended repo. Read AGENTS.md and PLANS.md. For each task, inspect git status, branch from main, implement only this scope, run tests, and report command outputs and unresolved blockers. Do not push or deploy unless separately authorized.

## CDM-001 — Verify foundation (Phase 1)
Inspect lockfiles, environment config, Docker build, liveness/readiness status, CI and tests. Run `docker compose config --quiet`, `docker compose up --build --wait`, curl both API endpoints and check UI ready. Run pytest, Ruff, lint, typecheck, build. Fix only foundation defects. Record actual checks in verification.md. No uploads, embeddings or RAG.

## CDM-004–005 — Ingestion design (Phase 2; do not start yet)
Create migrations and bounded PDF/TXT parser with page provenance, duplicate hashes, upload validation, persistent storage and status model. Use public fixtures only. Test empty, oversized, duplicate, invalid and scanned files. No embedding or generation until extraction is stable.

## CDM-006–007 — Job and chunk pipeline (Phase 2; gated)
Introduce retry-safe worker, fixed chunker with overlap and source offsets, embedding provider interface/test doubles, batched indexing. Validate 100-page PDF and job idempotency. No chat endpoint.

## CDM-008–009 — Baseline retrieval (Phase 3; gated)
Implement owner/document-scoped vector retrieval, structured citations, constrained prompt and abstention path. Test cross-scope negative cases with fixtures. Do not add reranking before baseline metrics exist.

Each later issue uses the same pattern: acceptance criterion and test first, actual results only.
