"""Measure retrieval quality on the golden dataset, without an LLM.

For every in-scope question it embeds the question, retrieves the top chunks and checks:
- article hit: a retrieved chunk overlaps one of the expected articles,
- answer hit: a retrieved chunk contains the expected answer text.

Usage (from the ingestion folder):
    uv run python -m ingestion.evaluate_retrieval
    uv run python -m ingestion.evaluate_retrieval --chunking fixed-1000-200 --k 5
"""

import argparse
import json
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import psycopg

from ingestion.config import settings
from ingestion.embeddings import VoyageEmbeddingProvider
from ingestion.index_act import to_pgvector
from ingestion.text import normalize

REPO_ROOT = Path(__file__).resolve().parents[3]
DATASET = REPO_ROOT / "evals" / "dataset.jsonl"
RESULTS_DIR = REPO_ROOT / "evals" / "results"

ARTICLE_HEADER = re.compile(r"(?<![\w„])Art\. (\d+(?:\[[0-9a-z]+\])?)\.(?:\d+\))? ")
ARTICLE_REF = re.compile(r"art\. (\d+(?:\[[0-9a-z]+\])?)")
ATTACHMENT_START = "Załącznik do obwieszczenia"
FETCH_LIMIT = 10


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


def evaluate(act_id: str, chunking: str, k: int) -> None:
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
            # Only wordings in force on the question's date (fixed-size chunks have no dates).
            rows = conn.execute(
                """
                SELECT chunk_index, content, article FROM chunks
                WHERE act_id = %s AND chunking = %s AND embedding_model = %s
                  AND (valid_from IS NULL OR valid_from <= %s)
                  AND (valid_to IS NULL OR valid_to > %s)
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (
                    act_id,
                    chunking,
                    provider.model,
                    item["as_of"],
                    item["as_of"],
                    to_pgvector(vector),
                    FETCH_LIMIT,
                ),
            ).fetchall()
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
    out_path = RESULTS_DIR / f"{run_at:%Y-%m-%d}_retrieval_{chunking}_{provider.model}_k{k}.json"
    out_path.write_text(
        json.dumps(
            {
                "run_at": run_at.isoformat(timespec="seconds"),
                "act_id": act_id,
                "chunking": chunking,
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
    args = parser.parse_args()
    evaluate(args.act, args.chunking, args.k)


if __name__ == "__main__":
    main()
