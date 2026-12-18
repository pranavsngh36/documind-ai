# ADR-007: Durable independent Q&A turns and source-aware history
Status: implemented; verification tracked separately.

Scope: Phase 4 only. Acceptance: create, append, reopen and delete conversations; upload/filter/select documents; view exact source highlights; usable desktop and mobile layouts; regressions pass. Non-goals: contextual follow-up generation, streaming, OCR, original PDF rendering, authentication, retrieval experiments and deployment.

- Store ordered complete Q&A turns in PostgreSQL (JSONB validated AnswerResult, question, explicit source IDs). Create only after a successful generation; abstentions are valid turns. First question is the title (100 characters), max 100 turns per conversation. List API paginates.
- Serialize appends with a conversation row lock. Generate outside the write transaction, then recheck every source's status/model and cited page span under row locks before persistence. Failed or deleted scopes do not save a turn. The response contains the saved conversation rather than a separate, potentially unsaved answer.
- Keep a normalized union of the conversation's selected document IDs. A document-delete trigger removes all associated conversations, intentionally including abstained turns and conversations with other sources. This is conservative source retention policy; explain it before deletion. Deleting a conversation alone preserves documents. This does not scrub arbitrary text a user typed in an unrelated conversation or physical backups/WAL.
- Existing stateless /chat remains supported. Conversation history is presentation/storage only; each new question uses its explicit selected scope, not previous message content.
- Three-column workspace at desktop widths; on narrower screens, show an on-demand citation panel and collapsible library. Extracted-text highlights use Unicode code points and recheck the exact quoted span from the live page. Plain React text rendering avoids HTML injection.
- Local-only single workspace; no tenant isolation, API quotas, or production authorization in this phase. External provider calls remain optional and billed only when deliberately configured. No retrieval quality metrics claimed.

Tradeoffs: deleting a source can remove useful unrelated turns in the same conversation; storing full results makes reload simple but increases DB volume and response size. No automatic retry of failed question submissions: an uncertain network result may already have been committed, so refresh history first. Offset pagination may shift when concurrent clients mutate data.
