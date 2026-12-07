# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Monorepo with pnpm workspaces and Turborepo.
- PostgreSQL with pgvector in Docker Compose.
- NestJS API with a `/health` endpoint that checks the database and pgvector, covered by an integration test.
- Next.js web app with a system status page.
- Python ingestion service (uv, FastAPI) with a `/health` endpoint and tests.
- ELI API downloader and PDF text extraction; the Labour Code consolidated text (law as of 2026-08-27).
- First golden dataset questions in `evals/dataset.jsonl`.
- GitHub Actions CI: TypeScript checks, API integration tests and Python checks with a real database.
- ADR-001: project scope and technology stack.
