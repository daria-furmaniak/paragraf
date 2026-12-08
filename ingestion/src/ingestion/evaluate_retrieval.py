"""Measure retrieval quality on the golden dataset, without an LLM.

For every in-scope question it embeds the question, retrieves the top chunks and checks:
- article hit: a retrieved chunk overlaps one of the expected articles,
- answer hit: a retrieved chunk contains the expected answer text.

Usage (from the ingestion folder):
    uv run python -m ingestion.evaluate_retrieval
    uv run python -m ingestion.evaluate_retrieval --chunking fixed-1000-200 --k 5
    uv run python -m ingestion.evaluate_retrieval --chunking structure-v1 --expand article

With --expand article (small-to-big) the search still runs over paragraph chunks, but every
hit is replaced by its whole article, so k counts articles, not paragraphs.
"""

import argparse
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from itertools import groupby
from pathlib import Path

import psycopg

from ingestion.config import settings
from ingestion.embeddings import VoyageEmbeddingProvider
from ingestion.index_act import to_pgvector
from ingestion.small_to_big import assemble_article
from ingestion.text import normalize

REPO_ROOT = Path(__file__).resolve().parents[3]
DATASET = REPO_ROOT / "evals" / "dataset.jsonl"
RESULTS_DIR = REPO_ROOT / "evals" / "results"

ARTICLE_HEADER = re.compile(r"(?<![\w„])Art\. (\d+(?:\[[0-9a-z]+\])?)\.(?:\d+\))? ")
ARTICLE_REF = re.compile(r"art\. (\d+(?:\[[0-9a-z]+\])?)")
ATTACHMENT_START = "Załącznik do obwieszczenia"
FETCH_LIMIT = 10
# Paragraph hits considered before grouping them into articles (small-to-big).
CANDIDATES = 50


def in_force(alias: str = "") -> str:
    """Chunks of one strategy whose wording is in force on the question's date.

    Fixed-size chunks have no dates, so they always pass the date filter.
    """
    c = f"{alias}." if alias else ""
    return f"""
        {c}act_id = %(act)s AND {c}chunking = %(chunking)s AND {c}embedding_model = %(model)s
        AND ({c}valid_from IS NULL OR {c}valid_from <= %(as_of)s::date)
        AND ({c}valid_to IS NULL OR {c}valid_to > %(as_of)s::date)
    """


CHUNK_QUERY = f"""
    SELECT chunk_index, content, article FROM chunks
    WHERE {in_force()}
    ORDER BY embedding <=> %(vector)s::vector
    LIMIT %(limit)s
"""

# Small-to-big: rank articles by their best paragraph, then return every chunk of them.
ARTICLE_QUERY = f"""
    WITH hits AS (
        SELECT id, article, embedding <=> %(vector)s::vector AS distance FROM chunks
        WHERE {in_force()}
        ORDER BY distance
        LIMIT %(candidates)s
    ), top_articles AS (
        SELECT article, MIN(distance) AS distance FROM hits
        GROUP BY article
        ORDER BY MIN(distance)
        LIMIT %(limit)s
    )
    SELECT c.chunk_index, c.content, c.article, c.id IN (SELECT id FROM hits) AS is_hit
    FROM chunks c JOIN top_articles t ON t.article = c.article
    WHERE {in_force("c")}
    ORDER BY t.distance, c.article, c.chunk_index
"""


@dataclass
class QuestionResult:
    id: str
    type: str
    articles: list[str]
    article_rank: int | None
    answer_rank: int | None
    retrieved: list[int]


def article_spans(full_text: str) -> dict[str, list[tuple[int, int]]]:
    """Map each article number to its (start, end) offsets in the normalized text.

    Only the attachment is parsed: the announcement before it quotes articles of other acts.
    An article can have several spans when the text contains two wordings of it.
    """
    start = full_text.find(ATTACHMENT_START)
    headers = list(ARTICLE_HEADER.finditer(full_text, max(start, 0)))
    spans: dict[str, list[tuple[int, int]]] = {}
    for i, match in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(full_text)
        spans.setdefault(match.group(1), []).append((match.start(), end))
    return spans


def locate(chunk: str, full_text: str) -> tuple[int, int] | None:
    """Find a normalized chunk in the normalized full text."""
    for offset in (0, 40, 120):
        probe = chunk[offset : offset + 80]
        if len(probe) < 40:
            break
        position = full_text.find(probe)
        if position != -1:
            start = max(position - offset, 0)
            return start, start + len(chunk)
    return None


def overlaps(span: tuple[int, int], others: list[tuple[int, int]]) -> bool:
    return any(span[0] < end and start < span[1] for start, end in others)


def first_rank(hits: list[bool]) -> int | None:
    return next((rank for rank, hit in enumerate(hits, start=1) if hit), None)


def fetch(
    conn: psycopg.Connection, params: dict, expand: str, max_article_chars: int
) -> list[tuple[int, str, str | None]]:
    """Return (chunk_index, content, article) of the top sources, best first."""
    if expand == "none":
        return conn.execute(CHUNK_QUERY, params).fetchall()

    rows = conn.execute(ARTICLE_QUERY, {**params, "candidates": CANDIDATES}).fetchall()
    articles = []
    for article, group in groupby(rows, key=lambda row: row[2]):
        chunks = list(group)
        content = assemble_article([(row[1], row[3]) for row in chunks], max_article_chars)
        articles.append((chunks[0][0], content, article))
    return articles


def evaluate(act_id: str, chunking: str, k: int, expand: str, max_article_chars: int) -> None:
    if expand == "article" and not chunking.startswith("structure"):
        raise SystemExit("--expand article needs structure-aware chunks (e.g. structure-v1)")
    if not settings.voyage_api_key:
        raise SystemExit("VOYAGE_API_KEY is not set (see .env.example)")

    items = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line]
    items = [item for item in items if not item["must_refuse"] and item.get("expected_text")]

    full_text = normalize(
        (REPO_ROOT / "data" / "raw" / act_id / "text.txt").read_text(encoding="utf-8")
    )
    spans = article_spans(full_text)

    provider = VoyageEmbeddingProvider(
        api_key=settings.voyage_api_key,
        model=settings.embedding_model,
        dimensions=settings.embedding_dimensions,
        batch_size=settings.embedding_batch_size,
    )
    vectors = provider.embed([item["question"] for item in items], input_type="query")

    results: list[QuestionResult] = []
    unlocated = 0
    with psycopg.connect(settings.database_url) as conn:
        for item, vector in zip(items, vectors, strict=True):
            params = {
                "act": act_id,
                "chunking": chunking,
                "model": provider.model,
                "as_of": item["as_of"],
                "vector": to_pgvector(vector),
                "limit": FETCH_LIMIT,
            }
            rows = fetch(conn, params, expand, max_article_chars)
            if not rows:
                raise SystemExit(f"No chunks for {act_id} / {chunking} / {provider.model}")

            articles = [ARTICLE_REF.search(ref).group(1) for ref in item["expected_articles"]]
            expected_spans = [span for article in articles for span in spans.get(article, [])]
            expected_text = normalize(item["expected_text"])
            article_hits, answer_hits = [], []
            for _, content, article in rows:
                chunk = normalize(content)
                if article is not None:
                    # Structure-aware chunks know their article.
                    article_hits.append(article in articles)
                else:
                    span = locate(chunk, full_text)
                    unlocated += span is None
                    article_hits.append(span is not None and overlaps(span, expected_spans))
                answer_hits.append(expected_text in chunk)

            results.append(
                QuestionResult(
                    id=item["id"],
                    type=item["type"],
                    articles=articles,
                    article_rank=first_rank(article_hits),
                    answer_rank=first_rank(answer_hits),
                    retrieved=[row[0] for row in rows],
                )
            )

    def recall(field: str, cutoff: int) -> float:
        hits = [r for r in results if (rank := getattr(r, field)) and rank <= cutoff]
        return round(len(hits) / len(results), 3)

    def mrr(field: str) -> float:
        ranks = [getattr(r, field) for r in results]
        return round(sum(1 / rank for rank in ranks if rank and rank <= k) / len(results), 3)

    summary = {
        "questions": len(results),
        f"article_recall@{k}": recall("article_rank", k),
        f"answer_recall@{k}": recall("answer_rank", k),
        f"article_recall@{FETCH_LIMIT}": recall("article_rank", FETCH_LIMIT),
        f"answer_recall@{FETCH_LIMIT}": recall("answer_rank", FETCH_LIMIT),
        f"answer_mrr@{k}": mrr("answer_rank"),
    }

    print(f"\n{'id':<8} {'articles':<20} {'art. rank':>9} {'ans. rank':>9}")
    for r in results:
        articles = ", ".join(r.articles)
        print(f"{r.id:<8} {articles:<20} {r.article_rank or '-':>9} {r.answer_rank or '-':>9}")
    print()
    for name, value in summary.items():
        print(f"{name:<20} {value}")
    if unlocated:
        print(f"\nWarning: {unlocated} retrieved chunks could not be located in the source text")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    run_at = datetime.now(UTC)
    strategy = chunking if expand == "none" else f"{chunking}+{expand}"
    out_path = RESULTS_DIR / f"{run_at:%Y-%m-%d}_retrieval_{strategy}_{provider.model}_k{k}.json"
    out_path.write_text(
        json.dumps(
            {
                "run_at": run_at.isoformat(timespec="seconds"),
                "act_id": act_id,
                "chunking": chunking,
                "expand": expand,
                "max_article_chars": max_article_chars if expand != "none" else None,
                "embedding_model": provider.model,
                "k": k,
                "summary": summary,
                "questions": [asdict(r) for r in results],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\nSaved {out_path.relative_to(REPO_ROOT)}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval on the golden dataset.")
    parser.add_argument("--act", default="kodeks-pracy")
    parser.add_argument("--chunking", default="fixed-1000-200")
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument(
        "--expand",
        choices=["none", "article"],
        default="none",
        help="article: replace paragraph hits with their whole articles (small-to-big)",
    )
    parser.add_argument("--max-article-chars", type=int, default=6000)
    args = parser.parse_args()
    evaluate(args.act, args.chunking, args.k, args.expand, args.max_article_chars)


if __name__ == "__main__":
    main()
