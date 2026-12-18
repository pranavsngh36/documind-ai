# ADR-004: Evidence-level, held-out evaluation
Status: proposed for Phase 6.
Decision: 50 human-verified questions: 30 dev, 20 test; identify evidence spans independent of chunk IDs. Freeze split and corpus hashes. Compare fixed k and context budget with identical corpus; exclude unanswerable questions from retrieval recall and separately measure abstention. Capture latency hardware/model config, token cost, confidence limitations and failures.
Alternatives: anecdotal demo (not reproducible), LLM judge alone (bias and variance).
Consequences: requires annotation and reproducible experiments. Small sample uncertainty reported; no invented improvements.
