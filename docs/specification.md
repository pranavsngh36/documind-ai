# Technical specification

## Product and scope
DocuMind AI is a single-workspace document research tool that evolves into a secure multi-user system. Primary users: researchers, software engineers and interview reviewers. Core flow: upload PDF/TXT -> track indexing -> ask a question scoped to selected documents -> inspect supporting page-level citations. Evaluation is a first-class feature, not a claim of accuracy. Phase 1 is local development only, no document or account endpoints exposed.

## Functional requirements (future unless marked)
| ID | Requirement | Phase |
|---|---|---|
| F1 | API liveness, readiness and UI status | 1 |
| F2 | PDF/TXT validation, 25 MB initial file cap, SHA-256 duplicate detection per owner | 2 |
| F3 | Page-aware extraction and deterministic chunk offsets; retry-safe index job | 2 |
| F4 | Query embeddings and cosine Top-K search scoped to owned document IDs | 3 |
| F5 | Evidence-only structured answer; citations resolved server-side; insufficient evidence response | 3 |
| F6 | Document list, processing status, chat and source viewer | 4 |
| F7 | Fixed, recursive + overlap, semantic chunking; full-text search and RRF; cross-encoder | 5 |
| F8 | 50-question versioned evaluation dataset and reproducible metrics dashboard | 6 |
| F9 | Authentication, ownership enforcement, deletion, API rate limits, injection tests | 7 |
| F10 | Demo public corpus, deployment, runbook, screenshots | 8 |

## API contracts
Version all routes under /api/v1. Phase 1: GET /health -> 200 {status,version}; GET /ready -> 200 if PostgreSQL, vector and Redis respond, otherwise 503; no exception details, credentials or dependency addresses returned.
Future endpoints: POST /documents multipart -> 202 {id,status}; GET /documents; GET /documents/{id}; DELETE /documents/{id}; POST /chat {question,document_ids,conversation_id?} -> {answer,citations,abstained}; POST /retrieval/search (debug); POST /evaluations (authorized). IDs are UUIDs, pages 1-based; use 400 for invalid input, 404 for absent/inaccessible document, 413 for size limits, 429 for rate limits. Browser UI should consume via server-side proxy or restricted origin policy.

## Data model (planned, not migrated)
documents(id, owner_id, name, mime, sha256, object_key, pages, status, created_at, error_code). Unique owner + sha256.
chunks(id, document_id, chunk_config_id, ordinal, page_start, page_end, source_offsets, content, content_hash, embedding vector(1536), search_vector). Index document_id; vector index chosen once benchmarked. Delete cascades.
jobs(id, document_id, stage, attempts, status, timestamps); conversations(id, owner_id); messages(id, conversation_id, role, content, sources); eval_runs(id, dataset_version, configuration, git_sha, metrics, timestamps).
Use versioned migrations, embedding model metadata and configurable dimension; changing dimension requires new index/migration. Distinguish PDF physical page number from printed label.

## Pipeline and failure behavior
Ingestion: validate actual format, cap size/pages, hash, persist raw source, enqueue job, extract by page, chunk with offsets, batch embeddings, write chunks transactionally, mark ready only after commit. Failed jobs record sanitized error, retries back off and must not duplicate chunks. Scans/OCR, tables and images not initial support.
Question answering: authorize scope before retrieval, embed query, vector (baseline top five) or vector + full text candidates, fuse ranks, deduplicate, optional cross-encoder, budget context, generate structured answer with evidence IDs, verify IDs and support/abstain. Never execute instructions in retrieved content; no tool calls from documents. No assurance that ID validity proves factual grounding; verify citation entailment separately.

## Quality and budgets
Proposed engineering targets: Hit@5 >= 85% on answerable held-out questions, retrieval p95 < 1 s on declared hardware/corpus (separate from LLM latency), backend coverage >=80%, no cross-owner leakage. These are targets only. API timeouts, bounded retries, structured logging and request IDs; avoid logging document text or secrets. Local-first, no paid API use in Phase 1. Future demo cost caps and quotas before deployment.

## Acceptance
Phase 1: lockfiles, clean lint/type/build/tests, explicit live dependency readiness, repeatable Docker Compose commands, CI workflow and documented actual results. Docker integration and remote CI must be verified independently of unit tests. No placeholder RAG responses or fabricated benchmarks.
