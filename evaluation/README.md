# Evaluation (planned)
No benchmark data or measured RAG metrics in Phase 1.
Phase 6: version public corpus + licensing provenance + SHA-256; annotate 50 questions with expected answer, source document ID, page, exact evidence text/offset and answerability. Split 30 dev/20 held-out. Compare fixed, recursive and semantic chunking, vector/hybrid and reranker on same eligible questions. Report Hit@5, Recall@5, MRR, answer correctness, citation support, abstention, latency percentiles and cost with sample size. Store run configuration, commit SHA and raw per-question outcomes. Never tune on test.
