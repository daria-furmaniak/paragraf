# @paragraf/api

NestJS backend for Paragraf: the agent loop, its tools and the HTTP API used by the web app, the MCP server and the evals.

## Run locally

From the repository root, with the database running (`docker compose up -d db`):

```bash
pnpm --filter @paragraf/api start:dev
curl -s localhost:3001/health
```

Configuration is read from the root `.env` file (see `.env.example`).

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health` | Checks the database connection and the pgvector extension. Returns 503 if either is unavailable. |

## Tests

```bash
pnpm --filter @paragraf/api test       # unit tests
pnpm --filter @paragraf/api test:e2e   # integration tests, need the database running
```
