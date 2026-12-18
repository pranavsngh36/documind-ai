# Phase 1 verification — 2026-12-18

Local execution environment: Linux x86_64, Python 3.12.16, Node 24.24.0, npm 11.21.3. Intended container/CI Node version is 22; those checks are pending. No paid APIs invoked.

| Check | Result |
|---|---|
| Install Python dev dependencies | passed |
| npm install and lockfile generation | passed |
| Ruff lint and formatting check | passed (10 Python files) |
| pytest with statement coverage | 11 passed; 100% (62/62 Phase 1 statements) |
| Node lint | passed |
| Next route type generation and TypeScript type check | passed |
| Next production build | passed |
| API HTTP liveness smoke | 200, status ok, version 0.1.0 |
| API HTTP readiness without dependencies | 503, postgres_vector=false, redis=false |
| UI HTTP smoke against running API without dependencies | rendered Backend not ready |
| YAML syntax parsing | passed (Compose/CI) |
| Docker Compose actual runtime, pgvector SQL and Redis integration | passed on GitHub Actions (see run below); Docker unavailable locally |
| GitHub Actions | passed: backend, frontend and compose-smoke |
| RAG accuracy/latency/cost/benchmark | not applicable in Phase 1 |

The coverage result tests the very small health/config scaffold and uses mocked dependency clients; it does not mean real database or Redis integration has been tested or future application code is covered. Test run emitted a Starlette deprecation warning about its httpx TestClient dependency; review at next dependency update. npm emitted an environment proxy-config warning and an ESLint support warning. Neither prevented local build. No license chosen yet; owner can choose one before broader reuse. Public repository and the exact tested source commit have been verified on GitHub.

## Remote verification
[Phase 1 CI run 50352301123](https://github.com/pranavsngh36/documind-ai/actions/runs/50352301123) completed successfully on source commit cd48225ed9805785343cee1a818be157bfe3036f.
- Backend: passed in 19 seconds (Python 3.12).
- Frontend: passed in 46 seconds (Node 22, npm ci, lint, typecheck, production build).
- Compose smoke: passed in 1 minute 14 seconds (config, build, wait for healthy services, health/readiness and frontend status, teardown).
- GitHub reported legacy Node 20 runtime warnings for checkout/setup actions, forced to Node 24 by runner. Non-blocking; update actions in a maintenance task.
- Documentation-only follow-up records these results without changing tested implementation.

The owner review and Phase 2 approval remain pending.

## Phase 2 — ingestion
Unit/API tests and the 100-page fixture, Docker smoke, lease recovery, provenance, vector dimension and deletion integration checks are configured. The hash provider is free and deterministic; OpenAI adapter is mocked, not exercised with live credentials. No RAG quality claims.

- Local: 34 tests passed, 337/422 statements covered (79.86%, rounded to 80%), Ruff and format passed, frontend lint/typecheck/production build passed. Dependencies passed pip check.
- [Phase 2 feature-branch CI run 50354261297](https://github.com/pranavsngh36/documind-ai/actions/runs/50354261297) completed successfully on a20f3be3036c078d664d3b63a9621f88e9e48f5f: backend 17s, frontend 49s, Compose smoke 2m4s.
- Integration smoke passed PDF upload via frontend proxy, 100 pages/100 chunks, duplicate hash, 1536-dimensional vectors, exact page spans, invalid/blank files, lease recovery with stale claim fencing, transient requeue, resumed processing, and cascading delete.
- CI reported 1.09s wall time for the generated 100-page text fixture (one small text line per page, local lexical hash vectors; not a general performance benchmark or semantic accuracy claim).
- Docker not installed locally; remote smoke exercised real PostgreSQL, vector extension and Redis. OpenAI adapter mocked only; external API not called. GitHub Actions runtime deprecation and Starlette TestClient warnings are non-blocking.
- Phase 2 owner approval to proceed to Phase 3 remains pending.

## Phase 3 — grounded Q&A
Local test suite and Docker end-to-end smoke cover document scope, retrieval, validated citation spans, abstention, provider failures and model-output rejection. OpenAI adapter exercised with mocked transport only.

- Local: 63 passed, 569/665 application statements covered (85.56%, rounded 86%), Ruff lint/format and frontend lint/typecheck/production build passed.
- [Phase 3 CI run 50356703604](https://github.com/pranavsngh36/documind-ai/actions/runs/50356703604) passed on 5ca45b88505b034b12c9a93c9cc3a0dc68ca5504: backend 22s, frontend 46s, Compose smoke 2m4s.
- Remote real pgvector integration passed selected-document vector search, exact page-2 citation, cross-document evidence, no-evidence abstention, invalid scope, 100-page synthetic PDF retrieval from exact physical page 73, incompatible model/unready document rejection, and corrupted source-span rejection. Phase 2 ingestion regression passed.
- Only the no-cost lexical/extractive mode was run end to end; OpenAI embedding and structured excerpt selection adapters are mocked, no paid requests. Citation provenance does not establish semantic accuracy or complete answers. No retrieval benchmark claimed.
- Node 20 Actions-runtime deprecation and Starlette TestClient warnings remain non-blocking. Owner approved proceeding to Phase 4.

## Phase 4 — persistent research workspace

- Local: 66 tests passed; 645/785 application statements covered (82.17%, rounded 82%); Ruff and format passed; frontend lint, typecheck and production build passed. Local Docker absent and Chromium wrapper lacked its executable; actual Compose and browser checks run on GitHub Actions.
- First test run 50358831132 failed installing Playwright on Ubuntu 26.04; pinned Compose runner to supported Ubuntu 24.04. Second run 50359392463 passed restart persistence API tests but failed a browser selector that matched both open and delete history buttons. Added distinct accessible names and corrected the selector.
- [Final Phase 4 CI run 50359974894](https://github.com/pranavsngh36/documind-ai/actions/runs/50359974894) passed all three jobs on 7df376b4b4ae1e233df6f6adfe99bba9d772c7a6: backend 25s, frontend 41s, Compose smoke 2m42s.
- API integration verified ordered two-turn history with exact citations and abstention, reload after backend restart, invalid scopes, explicit conversation deletion preserving documents, and deletion of source-dependent conversations.
- Chromium integration verified upload, worker indexing, filename filtering, explicit scope selection, answering, citation page highlight, second abstaining turn, page reload/reopen, no horizontal overflow at 1440px and 390px viewport widths, mobile library and citation panel, and confirmed document deletion. No recorded browser page errors.
- Captured and visually inspected the [desktop and mobile screenshot artifact](https://github.com/pranavsngh36/documind-ai/actions/runs/50359974894/artifacts/17255900170) (synthetic test documents; artifact retention is managed by Actions). Mobile viewer intentionally overlays transcript; close it to return to research. Sticky composer remains visible while scrolling. Not a full accessibility audit or cross-browser compatibility claim.
- Phase 2 100-page PDF ingestion and Phase 3 vector retrieval/citation regression both passed. No live OpenAI calls, no retrieval quality benchmark or production deployment. Conversation storage does not add contextual model memory; source deletion removes entire associated conversations. Owner approved proceeding to Phase 5.

## Phase 5 — advanced chunking and retrieval
- Verified Phase 4 origin/main at 07c54b2181d5930e45de0419113ccfe89ddd694a before starting.
- Local: 81 backend tests passed, 797/939 statements covered (84.88%, rounded 85%); all original 66 regressions passed. New chunking and ranking modules each reached 100% statement coverage in unit tests. Ruff lint/format, Next.js ESLint, TypeScript typecheck and production build passed.
- Added Docker integration for 12 synthetic fixture configurations and Chromium retrieval setting persistence checks. Smoke scripts parsed successfully. Docker/PostgreSQL/Chromium stack unavailable locally; full integration was executed on GitHub Actions after reauthorization.
- No paid API calls, no held-out benchmark, no claim of retrieval quality improvements. All configured remote gates passed before publication.


- [Phase 5 CI run 50390464313](https://github.com/pranavsngh36/documind-ai/actions/runs/50390464313) completed successfully on source commit eb73f675ddbbb09ab50b794813d09bf2110856ee: backend 28s, frontend 39s, Compose smoke 2m27s.
- Real PostgreSQL/pgvector/Redis integration verified all 12 synthetic configurations, unchanged default vector baseline, explicit source scope, page spans, validated citations, abstention, content deduplication, and retrieval config persistence. Phase 2 100-page PDF ingestion and Phase 3 grounded-answer regression passed.
- The [synthetic comparison artifact](https://github.com/pranavsngh36/documind-ai/actions/runs/50390464313/artifacts/17268112300) recorded 2 fixed chunks, 2 sentence chunks and 3 embedding-boundary chunks for the two-page original fixture. In all 12 combinations the correct evidence ranked first for the single test question. These are smoke results; no demonstrated improvement or general accuracy claim.
- Phase 4 persistence and Chromium regressions passed, including restored hybrid/lexical controls. Downloaded and visually inspected [desktop and mobile screenshots](https://github.com/pranavsngh36/documind-ai/actions/runs/50390464313/artifacts/17267712349). Mobile source panel overlays the transcript intentionally; no cross-browser or full accessibility claim.
- Default hash model is lexical, not inherently semantic; reranking is lexical rather than neural and English full-text search is not BM25. External embedding provider not exercised live. GitHub Actions Node 20 runtime and Starlette warnings remain non-blocking. Phase 6 remains pending owner approval.

## Phase 6 — reproducible evaluation

- Verified Phase 5 main at c1cbd6934cb9e1a06f9b05c57e049a1ce036f596 before starting.
- Local: 81 backend regression tests passed (797/939 statements, 85% rounded); 11 new evaluation tests passed. Ruff lint/format passed for both. Starlette TestClient deprecation warning remains. No application runtime or frontend changes. Docker unavailable locally; remote CI is the end-to-end benchmark gate.
- Frozen synthetic corpus, 30 dev and 20 held-out questions, document-disjoint splits. No paid calls or claimed results before actual benchmark execution.
- [Phase 6 CI run 50392490280](https://github.com/pranavsngh36/documind-ai/actions/runs/50392490280) passed on cfd6285b1e452c734e8f9db860c445b665301f31: backend 29s, frontend 47s, evaluation 1m14s, Compose smoke 2m55s. Existing ingestion, grounded Q&A, advanced retrieval, conversation persistence and Chromium checks passed.
- Evaluation used real PostgreSQL/pgvector, Redis, worker and FastAPI, with hash-words-v1 and extractive generation, 96/16 index units for all strategies (not app defaults). It completed 360 dev and 40 held-out paired retrieval/chat measurements; downloaded artifacts independently rescored and matched all summary metrics and selection, and compressed raw results verified again. [CI benchmark artifact](https://github.com/pranavsngh36/documind-ai/actions/runs/50392490280/artifacts/17269560759); [permanent recorded report and raw results](../evaluation/reports/2026-12-19/README.md).
- Dev-only rule selected sentence-hybrid-lexical. Held-out MRR@5 0.8333 to 0.8750, +0.0417 absolute (+5% relative); Hit@5 and Recall@5 unchanged at 87.5%, grounded-key match 56.25%, negative abstention 4/4, exact citation provenance 15/15 each. Retrieval p50 19.93 to 31.33 ms. No generalized improvement claimed; baseline remains default. Small synthetic AI-annotated corpus, no independent human review, no live external models or statistical significance claim. Existing Node Actions runtime warning non-blocking. Phase 7 pending owner approval.

## Phase 7 — protected workspaces and operational safeguards

- Verified Phase 6 origin/main ffd3004613abfbf74f259baced2dc9aa7e9ee18f before starting. Phase 7 changes were tested on an isolated feature branch; no external OpenAI calls, public deployment or credentials committed.
- Local: 95 backend tests passed (960/1142 application statements, 84% rounded); 14 added tests cover auth config, protected route denial, verified scope, CSRF, rate and outage handling, redacted validation and logs, actual body length, PDF timeout/crash. All 11 evaluation tests passed; Ruff lint/format and frontend ESLint, typecheck and production build passed. Starlette TestClient deprecation and npm environment warning remain non-blocking.
- [Final Phase 7 CI run 50394642253](https://github.com/pranavsngh36/documind-ai/actions/runs/50394642253) passed on 156bbfeb78f45f3c87efc80e28af614d853f491c: backend 23s, frontend 43s, evaluation 1m14s, protected security 2m28s, Compose smoke 2m49s. Docker unavailable locally; real integration executed on GitHub Actions.
- Protected security integration with random temporary credentials verified missing/invalid auth, per-workspace identical-content deduplication, cross-tenant document read/delete/page access rejection, vector/keyword/hybrid and mixed scope rejection, history read/append/delete rejection, source-deletion cascade without affecting another workspace, concurrent upload quota, conversation quota, browser proxy identity, origin denial, HttpOnly SameSite cookie, login/logout in Chromium, independent Redis rate buckets, fail-closed Redis outage and recovery. No personal data used. Tests use fresh database migration; no live migration of pre-existing user data was attempted.
- Existing ingestion, 100-page PDF ingestion, lease recovery, source citation, vector/keyword/hybrid retrieval, conversation persistence and desktop/mobile browser integration passed. Phase 6 benchmark ran all 400 paired requests again and independently recomputed matching metrics from downloaded raw records; historical Phase 6 report kept unchanged. No new performance improvement asserted.
- Deployment prerequisites: default local mode remains unauthenticated and loopback-only; protected mode is explicitly configured. Tenant isolation is application-level, not PostgreSQL RLS. Bearer credentials are operator-issued and require deliberate revocation/rotation; no MFA or OIDC. PDF subprocess limits are resource safeguards, not a complete malicious-code sandbox. No public TLS/edge rate limit, antivirus, independent pentest, live external model validation, production monitoring deployment or compliance claim. See [security runbook](security.md). Phase 8 pending owner approval.
