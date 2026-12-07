# ingestion

Python service that turns Polish legal acts into searchable chunks: it downloads acts from the Sejm ELI API, parses their structure, splits them into chunks, computes embeddings and stores them in PostgreSQL with pgvector.

## Run locally

From this folder, with the database running (`docker compose up -d db` in the repository root):

```bash
uv run uvicorn ingestion.api:app --reload --port 8001
uv run pytest
```