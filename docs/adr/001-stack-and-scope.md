# ADR-001: Project scope and technology stack

- **Status:** Accepted
- **Date:** 2026-12-07
- **Author:** Daria Furmaniak

## Context

Paragraf is an AI agent that answers questions about Polish law for sole traders and small businesses. Every answer must cite the specific article it is based on. It is a public portfolio project, so it has to:

- be easy to try: a public demo, a one-command local setup and an MCP server;
- show production-grade AI engineering: retrieval (RAG), agents with tool calling, evaluations, observability, cost control and LLM security;
- stay cheap to run and safe to publish: no secrets in the repo, capped API spend and only data that may be redistributed.

Polish legal text is hard to retrieve well. The language is heavily inflected, acts have a deep structure (article → paragraph § → point → letter), and articles often refer to one another ("art. 36 § 1 pkt 3"). This makes the retrieval design the core technical problem of the project.

## Decision

### Scope

- **Initial data:** the consolidated text (*tekst jednolity*) of the Polish Labour Code (*Kodeks pracy*), with an explicit "law as of" date.
- **Later:** a second act (e.g. the VAT Act or the Social Insurance Act) to show that the pipeline generalises.
- **Source:** the official ELI API of the Sejm (`api.sejm.gov.pl/eli`). Under art. 4 of the Polish Copyright Act, normative acts are not subject to copyright, so the texts may be stored in the repository.
- **Out of scope:** legal commentaries, court rulings, tax interpretations, user accounts and storing user data.

### Architecture

A monorepo with one TypeScript backend that serves every entry point (web demo, MCP server, evals). What the evals measure is therefore exactly what users test.

| Area | Choice |
| --- | --- |
| Monorepo | pnpm workspaces + Turborepo |
| Frontend | Next.js (App Router), Tailwind, Vercel AI SDK for streaming |
| API and agent | NestJS, Anthropic SDK, Zod for tool schemas and structured outputs |
| Database | PostgreSQL + pgvector, with Polish full-text search for hybrid retrieval |
| Ingestion | Python (managed with uv), FastAPI, Pydantic |
| MCP server | Official MCP TypeScript SDK, published to npm under a personal scope |
| Testing | Vitest, Playwright, pytest, ruff |
| Evals and observability | Golden dataset in the repo, LLM-as-judge, Langfuse |
| Infrastructure | Docker Compose, devcontainer, GitHub Actions |
| LLM provider | Anthropic Claude: a smaller model for the public demo, configurable through `.env` |

### Conventions

- **Language:** code, commits, README and ADRs are in English. The UI, the data and the evaluation questions are in Polish.
- **License:** MIT.
- **Secrets:** environment variables only, with `.env.example` documenting each one. A gitleaks pre-commit hook guards against leaks.
- **Commits:** Conventional Commits. Every stage ends with a merge to `main` and a CHANGELOG entry.

## Alternatives considered

- **Python for the whole backend (FastAPI + LangGraph).** This matches more job offers, but it would hide my strongest skills (production TypeScript and NestJS). I chose TypeScript for the product and Python for the ingestion pipeline. The pipeline is a natural fit for Python and shows working knowledge of the language.
- **A dedicated vector database (Qdrant, Pinecone, Weaviate).** It adds a service to run and pay for. pgvector keeps vectors, full-text search and metadata in one Postgres instance, which makes hybrid search and local setup simpler. I can revisit this if scale requires it.
- **An agent framework from day one (LangChain, LangGraph).** I write the agent loop first so that its behaviour is explicit and testable. A framework can be introduced later in its own ADR, with a comparison.
- **PDF as the source format.** The ELI API also serves HTML, which keeps more of the document structure and is easier to parse.
- **Polyrepo.** Separate repositories would make sharing schemas between the API, the MCP server and the evals harder, and reviewers would have more to clone.

## Consequences

- **Positive:** one `docker compose up` runs the whole system. Shared Zod schemas keep the API, the MCP server and the evals consistent. The stack mirrors what the job offers I am targeting ask for.
- **Negative:** two languages mean two toolchains in CI. I own the agent loop instead of using a framework's abstractions. Polish full-text search needs extra configuration, because PostgreSQL ships no Polish stemmer.
- **Follow-ups:**
    - ADR-002: chunking strategy, with measured comparison results.
    - ADR on the embedding model choice (it must handle Polish).
    - ADR on demo hosting and cost limits before the demo goes public.

## Open questions

- Which embedding model gives the best results on Polish legal text for the cost? This will be measured in stage 2.
- Where to host the API and the database for the public demo (Fly.io, Railway or AWS).
