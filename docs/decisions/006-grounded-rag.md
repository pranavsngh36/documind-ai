# ADR-006: Exact scoped vector baseline and verifiable extractive answers
Status: implemented in Phase 3; verification recorded in docs/verification.md.

Context: establish a transparent baseline before hybrid retrieval, reranking and benchmark tuning. Avoid paid APIs and hallucinated facts in development/CI.

Decision:
- Require explicit document UUIDs (1–20), ready status, a single persisted embedding-model ID, bounded question length and top-k (1–10). Reject unknown, mixed-model and not-ready scopes. This is document selection, not multi-user authorization; Phase 7 adds actual tenant isolation.
- Embed the question with the same provider/model as the selected documents. Perform exact pgvector cosine distance (<=>); rank by similarity then stable document/ordinal. Filter below configurable 0.15 similarity (uncalibrated heuristic), non-finite, mismatched scope or corrupted page spans. No ANN indexing or hybrid search yet.
- Validate each candidate against the corresponding PostgreSQL page substring. Cap each candidate at 2400 Unicode characters; source offsets reflect the returned span. Scores are similarity, not probabilities or confidence.
- The default generator extracts up to three relevant exact sentences using a conservative word-overlap heuristic. Optional OpenAI chat-completions adapter (configurable default gpt-5-mini, strict structured output) selects up to four excerpts. Both modes enforce that answer claims are identical to exact quoted text; the server never trusts model-provided page numbers or offsets. Unknown source IDs, missing quotes, unsupported paraphrases or malformed output cause abstention. For local hash vectors, validate question/quote lexical overlap as a second gate. Provider transport failures are 503, not evidence failure.
- Server assembles answer and numbered citations using only validated spans. Page API returns extracted page text; browser highlights Unicode code-point offsets. No persistent conversations or streaming yet.
- This design prevents invented answer text, but does not prove that a quote actually answers the question, covers all requested details, or is true. Prompt injection is treated as untrusted text; there are no tools or external actions in generation. Quality metrics and adversarial evaluation are future work.

Tradeoffs: conservative lexical mode misses paraphrases and nuanced/multi-hop questions; exact scan may become slow for large collections; model mode may select irrelevant quotes, and network calls cost money if explicitly enabled. No freeform synthesis until its faithfulness can be evaluated. Never interpret a similarity threshold as calibrated confidence.
