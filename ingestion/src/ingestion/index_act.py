"""Chunk an extracted act, embed the chunks and store them in PostgreSQL.

Re-running replaces the chunks of the same act, chunking strategy and embedding model.

Usage (from the ingestion folder):
    uv run python -m ingestion.index_act kodeks-pracy
"""

import argparse
import json
from pathlib import Path

import psycopg

from ingestion.chunking import fixed_size_chunks
from ingestion.config import settings
from ingestion.embeddings import VoyageEmbeddingProvider

DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "raw"


def to_pgvector(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.7g}" for value in vector) + "]"


def index_act(act_id: str, size: int, overlap: int) -> None:
    if not settings.voyage_api_key:
        raise SystemExit("VOYAGE_API_KEY is not set (see .env.example)")

    act_dir = DATA_DIR / act_id
    source = json.loads((act_dir / "source.json").read_text(encoding="utf-8"))
    text = (act_dir / "text.txt").read_text(encoding="utf-8")

    chunking = f"fixed-{size}-{overlap}"
    chunks = fixed_size_chunks(text, size=size, overlap=overlap)
    print(f"{act_id}: {len(chunks)} chunks ({chunking})")

    provider = VoyageEmbeddingProvider(
        api_key=settings.voyage_api_key,
        model=settings.embedding_model,
        dimensions=settings.embedding_dimensions,
        batch_size=settings.embedding_batch_size,
    )
    vectors = provider.embed([chunk.content for chunk in chunks], input_type="document")

    with psycopg.connect(settings.database_url) as conn, conn.cursor() as cur:
        cur.execute(
            "DELETE FROM chunks WHERE act_id = %s AND chunking = %s AND embedding_model = %s",
            (act_id, chunking, provider.model),
        )
        cur.executemany(
            """
            INSERT INTO chunks (act_id, source_eli, chunking, chunk_index, content,
                                page_start, page_end, embedding_model, embedding)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector)
            """,
            [
                (
                    act_id,
                    source["eli"],
                    chunking,
                    chunk.index,
                    chunk.content,
                    chunk.page_start,
                    chunk.page_end,
                    provider.model,
                    to_pgvector(vector),
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            ],
        )
    print(f"Stored {len(chunks)} chunks with {provider.model} embeddings")


def main() -> None:
    parser = argparse.ArgumentParser(description="Chunk, embed and store a legal act.")
    parser.add_argument("act_id", help="Folder name in data/raw, e.g. kodeks-pracy")
    parser.add_argument("--size", type=int, default=1000, help="Chunk size in characters")
    parser.add_argument("--overlap", type=int, default=200, help="Overlap in characters")
    args = parser.parse_args()
    index_act(args.act_id, args.size, args.overlap)


if __name__ == "__main__":
    main()
