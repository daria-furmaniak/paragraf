# Paragraf: notes for coding agents

Paragraf is an AI agent that answers questions about Polish law and cites the exact article behind every answer. It is a public portfolio project: code quality, tests and documented decisions matter as much as features.

## Repository layout

- `apps/api`: NestJS backend (agent, tools, HTTP API). Port 3001.
- `apps/web`: Next.js frontend. Port 3000. Read `apps/web/AGENTS.md` before changing it: this Next.js version differs from older ones (e.g. `cacheComponents` is on).
- `ingestion`: Python service for downloading, parsing, chunking and embedding legal acts. Managed with uv, not part of the pnpm workspace.
- `data/raw`: source texts with a `source.json` next to each. Never edit these by hand.
- `evals/dataset.jsonl`: golden dataset. One JSON object per line.
- `docs/adr`: architecture decision records. Add a new ADR for any significant decision.

## Commands

- Database: `docker compose up -d db`
- Everything in dev mode: `pnpm dev`
- TypeScript checks: `pnpm lint`, `pnpm typecheck`, `pnpm test`, `pnpm build`
- API integration tests: `pnpm --filter @paragraf/api test:e2e` (needs the database)
- Python (inside `ingestion`): `uv run ruff check .`, `uv run ruff format .`, `uv run pytest`

## Conventions

- TypeScript packages use ESM: local imports end in `.js` (e.g. `./db/db.service.js`).
- pnpm is pinned in the root `package.json`. pnpm enforces `minimumReleaseAge`: do not disable it; add a justified entry to `minimumReleaseAgeExclude` only when really needed.
- Code, comments, commits and docs are in English. UI text, data and eval questions are in Polish.
- Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `ci:`, `test:`). One topic per branch and pull request.
- Secrets live only in `.env`. Never print, log or commit API keys.
- Every change keeps CI green; new behaviour comes with tests.

## Rules for legal content

- Never state a legal fact from memory. Answers, tests and eval cases must be checked against the text in `data/raw`.
- Every answer must cite its article and the "law as of" date. If no source supports an answer, the agent must say so instead of guessing.
