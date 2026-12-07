# @paragraf/web

Next.js frontend for Paragraf. For now it shows a system status page that checks the API, the database and the pgvector extension.

## Run locally

From the repository root, with the database running (`docker compose up -d db`):

```bash
pnpm dev
```

This starts the API (port 3001) and the web app (port 3000) through Turborepo. Open http://localhost:3000.

The API address comes from `API_URL` and defaults to `http://localhost:3001`.
