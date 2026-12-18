# Phase 7 — protected workspace and operational safeguards

Scope CDM-019–022: authenticated workspace isolation, abuse controls, resource-bounded extraction, resilience, redacted logs, and adversarial end-to-end tests. Non-goals: public deployment, OIDC/password registration, MFA, completely isolated hostile-code execution, external pen test, compliance certification, and automated cloud budget enforcement.

## Local vs protected mode

Default `AUTH_MODE=local` is an unauthenticated **loopback-only** development mode to preserve previous local workflows and the frozen Phase 6 benchmark. Never expose it to remote users. Compose publishes only loopback ports. Backend and frontend share a named deployment environment but the worker is a trusted privileged application component. Local mode skips Redis request rate limiting; quotas still apply. Use `AUTH_MODE=token` for shared protected workspaces. Direct API calls use an Authorization bearer header; browser login stores the credential in an eight-hour HttpOnly SameSite=Strict cookie. HTTPS origin configuration enables the Secure attribute. Logout clears the browser cookie; it does not revoke the long-lived operator-issued token. Rotate/revoke a token by replacing/removing its digest and recreating services.

Create a credential locally (do not post the output publicly):

```sh
python - <<'PY'
import hashlib, json, secrets, uuid
token = secrets.token_urlsafe(32)
owner = str(uuid.uuid4())
print("Workspace token (keep private):", token)
print("WORKSPACE_TOKEN_HASHES=" + json.dumps({owner: hashlib.sha256(token.encode()).hexdigest()}, separators=(",",":")))
PY
```

Store the token securely, set `AUTH_MODE=token` and the resulting JSON hash mapping in a private `.env` (single-quote JSON if needed), and run `docker compose up --build --wait`. Multiple workspaces require distinct UUIDs and distinct digests. Use randomly generated 256-bit tokens, NOT human passwords; SHA-256 is appropriate for high-entropy random bearer secrets, not password storage. The operator must explicitly create a credential for the legacy workspace UUID `00000000-0000-0000-0000-000000000001` to access previous Phase 1–6 documents in token mode; new UUIDs cannot access those records. Back up the database before migration; migration 004 changes uniqueness to (workspace, SHA-256). Do not switch an exposed shared service back to local mode.

Use http://127.0.0.1:3000 or http://localhost:3000 for local testing. If a reviewed HTTPS reverse proxy is later configured, set `APP_ORIGIN` to its exact HTTPS origin, `ALLOWED_ORIGINS` to JSON array of permitted origins, configure TLS and trusted ingress limits, keep backend internal, and review deployment risks. The current release does NOT deploy such a proxy. Health/readiness endpoints return only booleans/version, no private document details. Token mode requires auth for protected routes, including interactive API docs.

## Controls

- Authentication before body parsing; UUID workspace comes only from a constant-time comparison of configured token digests. Client-supplied owner headers are ignored. Every document listing, status, deletion, page read, vector/keyword query and history operation includes workspace predicates; mixed foreign-document requests fail closed. Scope rechecked when persisting conversation results. No global deduplication side channel; document deletion cascades only linked history. Database role is trusted; no PostgreSQL RLS yet.
- Redis atomic fixed-window rate limiter: 240 authenticated requests/minute and 30 costly POSTs/minute/workspace by default; unauthenticated requests limited to 30/minute per actual peer (not arbitrary X-Forwarded-For). 429 with Retry-After, 503 fail-closed if limiter unavailable. A proxy shares its unauthenticated bucket. Edge rate limiting is still needed for public use; fixed windows allow bursts at expiry.
- Transaction-scoped advisory lock serializes new uploads and conversation creation; max 100 documents, 100 MiB original storage and 100 conversations per workspace. Duplicates do not consume additional quota; existing 100-turn-per-conversation limit maintained. These are logical limits, not total DB/WAL or model cost caps.
- Declared length required for protected POST data routes; actual bytes checked before parser; 30 second body deadline, 25 MiB file + multipart overhead, 16 KiB JSON; strict content type. Frontend proxy bounds bytes and checks mutation origins; backend checks configured origins. Frame denial, MIME sniff prevention, no-store private responses and referrer controls. CSP restricts framing/object/base/form but is not a strict script CSP.
- Linux-only PDF extraction child uses 512 MiB address space, 15 CPU seconds and 25s wall timeout, no inherited API credential environment, suppressed parser stderr. Container non-root, dropped capabilities, no-new-privileges and memory/PID limits. This is **resource isolation, not an OS security sandbox**: parser still shares container filesystem/network/user; a dedicated no-network sandbox, antivirus and infrastructure security review are required before public untrusted uploads. TXT extraction retains bounded existing behavior.
- Previous durable job leases/renewals, retry fencing, bounded external provider timeouts and SQL statement timeout remain. Failure behavior is explicit; no silently changed retrieval behavior. Prompt-injection defense remains limited to treating content as data, constrained exact quotes and no tools; it does not guarantee semantic correctness.
- Request telemetry: generated request ID, endpoint category (not raw URL), method, response status and elapsed milliseconds. No bodies, tokens, raw queries, filenames or workspace IDs; container access logging disabled. Worker emits sanitized error classes. No centralized collector, alerting, tracing backend, load test or formal external security audit yet.

## Verification

Run backend unit tests, frontend checks, existing Compose smoke and evaluation jobs plus dedicated protected Compose CI with random ephemeral tokens, two independent workspaces, cross-tenant direct API and browser proxy checks, quota races, rate limit, Redis outage/recovery and login/logout. CI artifacts from Phase 6 remain historical, not overwritten. Do not compare new latency with Phase 6 as an optimization claim. Run `python -m pytest -q evaluation/tests` for scoring regressions. See docs/verification.md for observed outcomes.
