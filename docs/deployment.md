# DocuMind AI v1.0 — release and deployment runbook

## Two deployment surfaces

**Public portfolio showcase:** a static, read-only replay of the frozen Phase 6 benchmark. GitHub Pages serves only five allowlisted static files (HTML, CSS, JavaScript, data JSON and .nojekyll). The build verifies SHA-256 checksums, recomputes all 400 scores and exports only the 40 held-out recordings, annotated questions and synthetic source pages. No API routes, database connection, authentication token, uploads, visitor tracking or paid model requests. There is no server-side dynamic RAG on the public site. Recorded timings represent the historical benchmark, not browser latency. GitHub Pages is used for a noncommercial portfolio project subject to its limits, not a hosted SaaS. No domain purchase.

**Full application:** remains runnable privately on a laptop or Linux Docker host with Next.js, FastAPI, PostgreSQL/pgvector, Redis and worker services. Default development setup uses no external model calls. The full application is not published to the internet in this release.

## Reproduce the showcase locally

Python 3.12, no additional package installs:

```sh
python -m scripts.build_demo --output demo-dist
python -m http.server 8080 --bind 127.0.0.1 --directory demo-dist
```

Open http://127.0.0.1:8080. Use a new or existing demo-only output folder; the script rejects unrelated files. The historical report remains unchanged and independently reproducible. Browser checks: install Playwright 1.55.0 and Chromium where supported, then run `python scripts/phase8_smoke.py demo-dist phase8-artifacts`.

## Publish/update static showcase

Enable GitHub Pages in this public repository (Settings → Pages → GitHub Actions). After verified CI for the exact source SHA, manually run **Publish read-only portfolio demo** on main in Actions. It explicitly gates on a successful CI run for that source commit, builds only the allowlisted folder and uploads only demo-dist, then uses the GitHub Pages deployment action with narrowly scoped permissions. Confirm the deployment job succeeded and inspect the published URL. No automatic deployment on push. To roll back, revert via a tested commit and dispatch again, or disable Pages in Settings. Do not publish the full repository root or an `.env`. GitHub Pages usage limits and official setup: https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits and https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages.

## Run the full local application

```sh
cp .env.example .env
docker compose up --build --wait
```

Open http://127.0.0.1:3000. See [security runbook](security.md) for token mode, credentials and current limits. If needed, back up PostgreSQL before upgrading an existing volume:

```sh
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > documind-backup.sql
```

Store the backup privately outside the public checkout, never commit it. Test restoring into a disposable database before upgrading valuable data; this release did not migrate a live user database. Stop with `docker compose down`; do not use `-v` unless intentionally deleting data. Roll back a schema change using a tested backup and matching earlier code (not merely a code checkout). Local-only mode is unauthenticated, do not expose it. Public multiuser deployment would require separate explicit review and approval: TLS, perimeter rate limits, genuine parser sandbox, database access hardening, backups, monitoring and cost controls. Do not enable external providers without authorization; no paid service or deployment infrastructure provisioned.

## Release checklist

- Exact Phase 7 base verified; release version synchronized across frontend/backend.
- Historical report checksums and independent scoring checked; no tuning on held-out questions.
- Unit, frontend build, full Compose smoke, protected-mode security, benchmark reproduction and static demo browser checks green.
- Publish tested source to main, deploy only static replay after explicit owner approval, verify URL and record observed outcome.
- Create v1.0.0 release/tag at verified source commit. Release notes must state limitations and link benchmark evidence.
