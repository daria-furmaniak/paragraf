"""Embed the structure-aware units of an act and store them in PostgreSQL.

Reads data/processed/<act>/units.jsonl (written by `ingestion.parse_act`), skips repealed
units and stores the rest under the chunking name "structure-v1". Re-running replaces
the chunks of the same act, strategy and embedding model.

Usage (from the ingestion folder):
    uv run python -m ingestion.index_units kodeks-pracy
"""

import argparse
import json
from pathlib import Path

import psycopg

from ingestion.config import settings
from ingestion.embeddings import VoyageEmbeddingProvider
from ingestion.index_act import to_pgvector

REPO_ROOT = Path(__file__).resolve().parents[3]
CHUNKING = "structure-v1"


def index_units(act_id: str) -> None:
    if not settings.voyage_api_key:
        raise SystemExit("VOYAGE_API_KEY is not set (see .env.example)")

    act_dir = REPO_ROOT / "data"
    units_path = act_dir / "processed" / act_id / "units.jsonl"
    source = json.loads((act_dir / "raw" / act_id / "source.json").read_text(encoding="utf-8"))
    units = [json.loads(line) for line in units_path.read_text(encoding="utf-8").splitlines()]
    units = [unit for unit in units if not unit["repealed"]]
    print(f"{act_id}: {len(units)} units in force or dated ({CHUNKING})")

    provider = VoyageEmbeddingProvider(
        api_key=settings.voyage_api_key,
        model=settings.embedding_model,
        dimensions=settings.embedding_dimensions,
        batch_size=settings.embedding_batch_size,
    )
    vectors = provider.embed([unit["content"] for unit in units], input_type="document")

    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "DELETE FROM chunks WHERE act_id = %s AND chunking = %s AND embedding_model = %s",
            (act_id, CHUNKING, provider.model),
        )
        cur.executemany(
            """
            INSERT INTO chunks (act_id, source_eli, chunking, chunk_index, content,
                                page_start, page_end, embedding_model, embedding,
                                unit_id, article, paragraph, valid_from, valid_to)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s, %s, %s, %s, %s)
            """,
            [
                (
                    act_id,
                    source["eli"],
                    CHUNKING,
                    index,
                    unit["content"],
                    unit["page_start"],
                    unit["page_end"],
                    provider.model,
                    to_pgvector(vector),
                    unit["id"],
                    unit["article"],
                    unit["paragraph"],
                    unit["valid_from"],
                    unit["valid_to"],
                )
                for index, (unit, vector) in enumerate(zip(units, vectors, strict=True))
            ],
        )
    print(f"Stored {len(units)} chunks with {provider.model} embeddings")


def main() -> None:
    parser = argparse.ArgumentParser(description="Embed and store structure-aware units.")
    parser.add_argument("act_id", help="Folder name in data/processed, e.g. kodeks-pracy")
    args = parser.parse_args()
    index_units(args.act_id)


if __name__ == "__main__":
    main()
