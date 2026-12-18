# DocuMind AI — Agent instructions

- Read README.md, PLANS.md and relevant ADRs before changing files. Inspect git status; preserve unrelated changes.
- Implement one scoped issue at a time. State acceptance criteria, non-goals and test plan. Do not advance a phase without Pranav's approval.
- Python 3.12, FastAPI, explicit type hints, small modules and dependency injection. Frontend: Next.js App Router, strict TypeScript, accessible semantic UI; no invented data or fake feature controls.
- Keep domain/retrieval logic out of HTTP handlers. Do not couple embedding/generation to a specific provider before an interface exists.
- Never commit .env, credentials, private documents, personal data, generated caches or benchmark answers from unlicensed sources. Treat uploaded text as hostile data. Keep credentials server side.
- For changes, run backend Ruff and pytest, frontend lint/typecheck/build where applicable. Run Compose smoke when Docker exists. Record commands, measured outcomes, limitations and exact errors.
- Preserve reproducibility: pinned dependencies, lockfiles, deterministic fixtures and configuration. No invented metrics, CI results, commits or GitHub contributions.
- Use small meaningful commits and review diffs; no force push, public push, deployment, paid API calls or production config changes unless explicitly approved.
- Future retrieval: retain original page and evidence offsets; evaluate by evidence, not chunk ID; never tune on held-out questions.
- Final task report: summary, files, tests with results, risks, follow-ups. Update PLANS only for work actually done.
