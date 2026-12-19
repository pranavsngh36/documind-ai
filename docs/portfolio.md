# Portfolio case study — DocuMind AI

**Author:** Pranav Singh · MSc Data Science / software engineering project.

## Project pitch (30 seconds)

DocuMind AI is a document research system that ingests PDF and TXT documents into a page-aware vector store, retrieves scoped evidence, and returns exact quotes with traceable citations. I built a full-stack workflow with Next.js/TypeScript, Python/FastAPI, PostgreSQL/pgvector, Redis and Docker, then evaluated alternative retrieval configurations against document-disjoint datasets. The public showcase replays real recorded benchmark results, not simulated live AI; the complete application runs locally.

## Evidence-based resume wording

- Built a document Q&A platform with page-aware ingestion, pgvector and keyword retrieval, grounded extractive answers, citation inspection and persistent research history using Next.js, FastAPI, Redis and PostgreSQL.
- Developed a reproducible RAG evaluation harness with 50 annotated synthetic questions and 400 paired evaluations across 12 tuning configurations; improved held-out MRR@5 from 0.8333 to 0.8750 (5% relative), with recall unchanged at 87.5% and higher retrieval latency.
- Implemented token-protected workspaces, tenant-scoped repositories, Redis rate limits, resource-bounded document parsing and automated security/regression integration tests.

Do not claim that open-source users, production traffic, revenue, external penetration testing, human-reviewed annotations, neural reranking or live commercial LLM evaluations were measured. Explain that the baseline remains the app default, and that the public demo is a benchmark replay.

## Interview discussion

- **Why RRF?** Combine ranks from cosine and lexical search without trying to calibrate incomparable channel scores. Reranker is lexical, not a neural cross-encoder.
- **Why keep page offsets?** Exact document/page/source spans provide an inspectable provenance contract and allow gold evidence matching independently of chunk IDs.
- **Why split by document?** Avoid the same documents in tuning and testing. Choose challenger by dev-only selection rule and hold test untouched.
- **What did the experiment show?** Better ranking positions (MRR +5% relative), no increase in recall or answer-key accuracy, and slower retrieval. Use baseline by default until evidence supports changing it.
- **What would change for production?** Robust isolation and credentials, edge controls, dedicated no-network parser sandbox, real-world reviewed corpus, semantic evaluation, independently reviewed security and operational monitoring.
- **How to demonstrate?** Show a recorded answer and citation in the static replay, switch configuration and explain the measured ranking/latency trade-off, then run the actual Docker app locally with an original TXT fixture. No paid dependency is needed for the default path.

[Full benchmark](../evaluation/reports/2026-12-19/README.md) · [Security and limits](security.md) · [Verification history](verification.md).
