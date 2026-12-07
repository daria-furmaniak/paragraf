# Paragraf

An AI agent that answers questions about Polish law for sole traders and small businesses, and cites the exact article behind every answer.

> **Status:** work in progress. The project foundation is in place; retrieval and the agent are next. See the [roadmap](#roadmap).

> **Disclaimer:** Paragraf is a portfolio project. Its answers are for information only and are **not legal advice**. The data reflects the law as of a specific date (see [Data](#data)).
>
> *Odpowiedzi mają charakter wyłącznie informacyjny i nie stanowią porady prawnej.*

## Quick start

Requirements: Docker, Node.js 24 with pnpm, and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/daria-furmaniak/paragraf.git
cd paragraf
cp .env.example .env          # add your ANTHROPIC_API_KEY when the agent lands
docker compose up -d db
pnpm install
pnpm dev                      # API on :3001, web app on :3000
```

Open http://localhost:3000 to see the system status page.

## Architecture

| Part | Path | Stack |
| --- | --- | --- |
| Web app | `apps/web` | Next.js, Tailwind |
| API and agent | `apps/api` | NestJS, PostgreSQL client |
| Ingestion | `ingestion` | Python, uv, FastAPI, pdfplumber |
| Database | `docker-compose.yml` | PostgreSQL with pgvector |
| Evaluations | `evals` | Golden dataset of questions with expected articles |
| Decisions | `docs/adr` | Architecture decision records |

Why this stack: see [ADR-001](docs/adr/001-stack-and-scope.md).

## Data

| Act | Source | Law as of |
| --- | --- | --- |
| Labour Code (*Kodeks pracy*) | Consolidated text announced on 2026-09-01 (Dz.U. 2026 poz. 1245), from the [Sejm ELI API](https://api.sejm.gov.pl/eli/acts/DU/2026/1245) | 2026-08-27 |

Normative acts are not subject to copyright in Poland (art. 4 of the Copyright Act), so the source texts are stored in `data/raw`. The consolidated text also contains some provisions in two versions: the wording in force on that date and a later wording with its entry-into-force date. Amendments published after the consolidated text are not included.

## Development

```bash
pnpm lint && pnpm typecheck && pnpm test   # TypeScript
pnpm --filter @paragraf/api test:e2e       # API integration tests (needs the database)

cd ingestion
uv run ruff check . && uv run pytest       # Python
```

CI runs all of the above on every pull request.

## Roadmap

- [x] **Stage 0:** monorepo, database, CI, source data
- [ ] **Stage 1:** baseline RAG and first evaluation results
- [ ] **Stage 2:** structure-aware chunking, hybrid search and re-ranking
- [ ] **Stage 3:** agent with tool calling (lookups, deadline calculators)
- [ ] **Stage 4:** MCP server
- [ ] **Stage 5:** observability, evals in CI, public demo

## License

[MIT](LICENSE)
