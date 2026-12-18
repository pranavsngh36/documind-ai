# Execution plan

Owner: Pranav Singh. Repository: pranavsngh36/documind-ai.
Schedule estimates are working-day targets, not guarantees.

| Milestone | Scope | Exit gate |
|---|---|---|
| v0.1 Phase 1 | Foundation, local runtime, local tests, CI, docs | health + readiness, successful Compose smoke and remote CI |
| v0.2 Phase 2 | PDF/TXT ingestion, page offsets, hashes, jobs, embeddings | index a 100-page text PDF; failures retry safely |
| v0.3 Phase 3 | Baseline vector retrieval, grounded generation, citations | upload-to-answer with validated evidence and abstention |
| v0.4 Phase 4 | Workspace, conversation and citation preview | accessible upload-to-answer flow |
| v0.5 Phase 5 | Alternative chunkers, hybrid RRF and optional reranker | compare configurations on tuning set |
| v0.6 Phase 6 | 50 annotated Q/A/evidence questions; metrics tooling | frozen test set and reproducible run artifacts |
| v0.9 Phase 7 | auth/isolation, abuse limits, resilience, tests, observability | adversarial and integration checks pass |
| v1.0 Phase 8 | docs, demo, deployment, measured portfolio story | validated release and CI; explicit deployment approval |

## Phase 1 gate

- [x] Source scaffolding and design documents
- [x] CI workflow definition and smoke commands
- [x] Compose runtime smoke in Docker-enabled GitHub Actions environment
- [x] Remote code publication and actual CI run verified
- [x] Owner approves Phase 2

## Phase 2 gate

- [x] Versioned migration, bounded PDF/TXT extraction and fixed chunking with page offsets
- [x] Durable worker with retries and embedding provider interface
- [x] Upload/list/status/delete API and basic workspace
- [x] Local checks and remote 100-page smoke, lease recovery, pgvector storage and deletion verification
- [x] Owner approves Phase 3

## Phase 3 gate

- [x] Scoped exact pgvector retrieval with model consistency and page-span verification
- [x] Conservative grounded answer generation, citations, and abstention
- [x] Question form and clickable extracted-page preview
- [x] Local and remote end-to-end verification before publication
- [x] Owner approves Phase 4

## Phase 4 gate

- [x] Versioned persistent conversation schema and API
- [x] Responsive document research workspace and extracted-page viewer
- [x] Local backend and frontend checks
- [x] Remote persistence, browser, and regression tests
- [x] Owner approves Phase 5

## Phase 5 gate

- [x] Alternative bounded chunkers, persisted configuration and page spans
- [x] PostgreSQL keyword search, RRF fusion, configurable lexical reranker and baseline API
- [x] Local tests and frontend checks
- [x] Real pgvector, end-to-end comparison and browser regression tests
- [x] Owner approves Phase 6

## Phase 6 gate

- [x] Frozen 50-question corpus and document-disjoint splits
- [x] Evaluation metrics, dev-only selection, reproducible runner and reports
- [x] Local regression checks
- [x] Remote full benchmark and regression CI
- [x] Owner approves Phase 7

## Phase 7 gate

- [x] Workspace authentication, ownership and tenant-scoped repositories
- [x] Rate and resource limits, redacted request telemetry
- [x] Local final backend/frontend checks
- [x] Remote adversarial integration, browser, benchmark and regression CI
- [x] Owner approves Phase 8

## Phase 8 gate

- [x] Owner approves public read-only showcase and zero paid spend
- [x] Reproducible static benchmark replay, version bump, deployment runbook and portfolio case study
- [ ] Local verification
- [ ] Remote CI incl. full static demo browser checks
- [ ] Publish verified main, verify live Pages showcase and tag v1.0.0 release

## Execution template
Issue ID / scope / non-goals / acceptance criteria / changes / tests / risks / follow-up.
Record observed outcomes in docs/verification.md. Do not declare Phase 1 fully complete while infrastructure checks remain unverified.
