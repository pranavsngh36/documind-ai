# ADR-005: Durable ingestion with PostgreSQL claim leases and Redis wakeups
Status: implemented in Phase 2; verification recorded separately.

Context: upload-to-index lifecycle must survive worker failures, remain reproducible, and avoid paid APIs during CI.

Decision:
- Bounded document bytes stored in PostgreSQL bytea for the local prototype; SHA-256 uniqueness is workspace-wide. This avoids a dual-write gap between file store and job state. Use object storage in production.
- Versioned transactional SQL migration uses an advisory lock; a one-shot Compose migrate service precedes API and worker. Existing Phase 1 DB volume can be upgraded.
- Durable job columns share the documents table. Claim with FOR UPDATE SKIP LOCKED; lease/token fences stale workers; expired leases reclaimed, bounded retries with exponential delay; all page/chunk writes and ready status committed atomically. Redis sends bounded best-effort wakeups; periodic DB polling guarantees recovery from lost notification.
- Parser uses pypdf and UTF-8 TXT; page numbers are 1-based, TXT form feeds mark page breaks. Chunks do not span pages; offset indexing is Python Unicode code points in extracted text, not PDF bytes or printed labels. The fixed chunker uses regex word/punctuation units rather than LLM tokens. Size/overlap and provider model are stored per document.
- EmbeddingProvider abstraction, deterministic normalized lexical hash baseline default, optional text-embedding-3-small with 1536 float dimensions using the OpenAI API. Never claim hash vectors capture semantic similarity. Model consistency required for future retrieval. No API calls made unless explicitly configured.
- Local-only browser proxy and API upload length guard. No authentication or tenant isolation yet, no internet deployment. Limits are prototype guardrails, not a complete malicious-PDF resource sandbox. No OCR, tables or image understanding.

Tradeoffs: PostgreSQL bytea increases DB storage; one job per document hash simplifies idempotency but reindex requires delete/re-upload; embedding batches are memory resident until atomic completion; very large/dense documents can exceed chunk limits; network API failures may incur repeated paid calls if explicitly configured.

Alternatives: Celery with separate broker result store (more dependencies and dual-write complexity); in-process FastAPI background task (not durable); managed object and vector stores (cost/operational burden).
