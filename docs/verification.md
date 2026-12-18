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
| Docker Compose actual runtime, pgvector SQL and Redis integration | not run — Docker unavailable |
| GitHub Actions | not yet verified |
| RAG accuracy/latency/cost/benchmark | not applicable in Phase 1 |

The coverage result tests the very small health/config scaffold and uses mocked dependency clients; it does not mean real database or Redis integration has been tested or future application code is covered. Test run emitted a Starlette deprecation warning about its httpx TestClient dependency; review at next dependency update. npm emitted an environment proxy-config warning and an ESLint support warning. Neither prevented local build. No license chosen yet; owner can choose one before broader reuse. Public repository creation confirmed separately; no claim of remote CI success.

## Remaining gate
On a Docker-enabled machine, run `docker compose config --quiet`, `docker compose up --build --wait`, inspect readiness/healthy containers, confirm UI reports Backend ready, then `docker compose down`. GitHub CI includes equivalent smoke. Record genuine results, then review before Phase 2.
