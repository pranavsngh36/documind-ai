# GitHub issue roadmap (draft backlog)

These are proposed issue IDs, not published GitHub issue numbers. Phase 1 only is in implementation. Label by phase and type. Create live issues after repo access is available.

| ID | Milestone | Title | Acceptance criterion / dependencies |
|---|---|---|---|
| CDM-001 | v0.1 | Initialize monorepo and stack | Docker services and lockfiles; health API |
| CDM-002 | v0.1 | Verify Compose and CI | real dependency smoke and green CI |
| CDM-003 | v0.1 | Write architecture and execution policies | ADRs, specification, AGENTS, PLANS |
| CDM-004 | v0.2 | Document metadata and migrations | constraints, owner scope, test migration |
| CDM-005 | v0.2 | Secure PDF/TXT upload parser | bounded file checks and page offsets |
| CDM-006 | v0.2 | Async job lifecycle | idempotent retry and explicit failed state |
| CDM-007 | v0.2 | Fixed chunker and embedding interface | 100-page fixture with traceable spans |
| CDM-008 | v0.3 | Vector baseline | top-k scoped queries and integration tests |
| CDM-009 | v0.3 | Grounded generation and abstention | validated evidence IDs and no-evidence test |
| CDM-010 | v0.4 | Document workspace | upload and processing status |
| CDM-011 | v0.4 | Chat and citation preview | links to source pages |
| CDM-012 | v0.5 | Recursive and semantic chunkers | deterministic configs and offset tests |
| CDM-013 | v0.5 | Full-text and RRF | hybrid retrieval and rank fusion tests |
| CDM-014 | v0.5 | Cross-encoder adapter | relevance/latency compare, feature flag |
| CDM-015 | v0.6 | Annotate public corpus | 50 verified Q/A/evidence, frozen 30/20 split |
| CDM-016 | v0.6 | Retrieval metric harness | Hit@5, recall, MRR, run artifacts |
| CDM-017 | v0.6 | Answer evaluation | citation support, abstention, correctness |
| CDM-018 | v0.6 | Benchmark report/dashboard | real results and latency/cost limitations |
| CDM-019 | v0.9 | Auth and tenant authorization | cross-user access tests |
| CDM-020 | v0.9 | Abuse/file/prompt security | adversarial fixtures and rate limiting |
| CDM-021 | v0.9 | Reliability and observability | timeout/retry tests, sanitized logs |
| CDM-022 | v0.9 | End-to-end checks | full upload-answer-citation flow |
| CDM-023 | v1.0 | Deploy demo with budget cap | explicit approval; validated demo |
| CDM-024 | v1.0 | Portfolio release | reproducible README, screenshots, limitations |

Dependency order: complete Phase 1 gate before 2; build baseline before optimization; freeze benchmark before final evaluation; no public document management before authorization.
