import psycopg
from fastapi import FastAPI, HTTPException

from ingestion.config import settings

app = FastAPI(title="Paragraf ingestion")


@app.get("/health")
def health() -> dict[str, str]:
    try:
        with psycopg.connect(settings.database_url, connect_timeout=3) as conn:
            row = conn.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
            ).fetchone()
    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail={"status": "error", "message": "database is unavailable"},
        ) from None

    if row is None:
        raise HTTPException(
            status_code=503,
            detail={"status": "error", "message": "pgvector extension is not installed"},
        )

    return {"status": "ok", "db": "ok", "pgvector": row[0]}
