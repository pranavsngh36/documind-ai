# ADR-003: Local-first and asynchronous ingestion
Status: accepted for foundation; worker/auth choices planned.
Decision: Redis provisioned now; background job worker and retry policy in Phase 2. Credentials via env, no public DB/cache ports. Never expose document endpoints to public internet before user isolation, auth, limits and deletion are verified. Treat retrieved content as untrusted.
Alternatives: synchronous ingestion (simple but timeouts), distributed services (complex); auth provider choice deferred pending deployment and cost constraints.
Consequences: no service fees in initial development; Docker required for full integration. Default password is local-only.
