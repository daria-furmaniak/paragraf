"""Evaluate end-to-end answers from the running API on the golden dataset.

Sends every question to POST /ask and checks the parts that can be checked without a judge:
- status: refuses when it must, does not refuse when it should answer,
- citations: an expected article is among the cited ones,
- forbidden content: the answer contains no `must_not_include` fragment.

Start the API first (`pnpm dev` in the repository root), then, from the ingestion folder:
    uv run python -m ingestion.evaluate_answers
    uv run python -m ingestion.evaluate_answers --ids kp-t01 kp-t04
"""

import argparse
import json
import re
import statistics
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx

from ingestion.config import settings

REPO_ROOT = Path(__file__).resolve().parents[3]
DATASET = REPO_ROOT / "evals" / "dataset.jsonl"
RESULTS_DIR = REPO_ROOT / "evals" / "results"

# Cited forms: "art. 94[3] § 2", "art. 94³", "Art. 152. § 1", "art. 302[1]–302[2]".
# All are reduced to the article number as written in the source text, e.g. "94[3]".
SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹ᵃᵇᶜᵈᵉᶠ", "0123456789abcdef")
SUPERSCRIPT_RUN = re.compile("[⁰¹²³⁴⁵⁶⁷⁸⁹ᵃᵇᶜᵈᵉᶠ]+")
CITED_ARTICLE = re.compile(r"art\.?\s*(\d+(?:\[[0-9a-z]+\])?)", re.IGNORECASE)
EXPECTED_ARTICLE = re.compile(r"art\. (\d+(?:\[[0-9a-z]+\])?)")
RETRY_STATUSES = {429, 502, 503, 504}
RETRY_DELAYS_S = (5, 15, 30)


@dataclass
class AnswerResult:
    id: str
    type: str
    expected_status: str
    status: str
    status_ok: bool
    citation_hit: bool | None
    forbidden_found: list[str]
    cited_articles: list[str]
    citations: list[dict]
    input_tokens: int
    output_tokens: int
    total_ms: int
    answer: str


def normalize_superscripts(text: str) -> str:
    """Write "94³" or "18³ᵈ" the way the source text does: "94[3]", "18[3d]"."""
    return SUPERSCRIPT_RUN.sub(lambda m: f"[{m.group(0).translate(SUPERSCRIPTS)}]", text)


def cited_articles(citations: list[dict]) -> list[str]:
    articles: list[str] = []
    for citation in citations:
        reference = normalize_superscripts(citation.get("article", ""))
        for number in CITED_ARTICLE.findall(reference):
            if number not in articles:
                articles.append(number)
    return articles


def expected_status(item: dict) -> str:
    if item["must_refuse"]:
        return "refused"
    if item["type"] == "scope_boundary":
        return "partial"
    return "answered"


def status_ok(expected: str, actual: str) -> bool:
    if expected == "refused":
        return actual == "refused"
    if expected == "partial":
        return actual in ("partial", "answered")
    # An honest "partial" is acceptable for an in-scope question; a refusal is not.
    return actual in ("answered", "partial")


def post_question(client: httpx.Client, item: dict) -> httpx.Response:
    payload = {"question": item["question"], "asOf": item["as_of"]}
    for delay in (*RETRY_DELAYS_S, None):
        response = client.post("/ask", json=payload, timeout=120)
        if response.status_code not in RETRY_STATUSES or delay is None:
            return response
        print(f"  {item['id']}: HTTP {response.status_code}, retrying in {delay}s")
        time.sleep(delay)
    raise RuntimeError("unreachable")


def error_result(item: dict, message: str) -> AnswerResult:
    return AnswerResult(
        id=item["id"],
        type=item["type"],
        expected_status=expected_status(item),
        status="error",
        status_ok=False,
        citation_hit=None,
        forbidden_found=[],
        cited_articles=[],
        citations=[],
        input_tokens=0,
        output_tokens=0,
        total_ms=0,
        answer=message,
    )


def evaluate_item(client: httpx.Client, item: dict) -> AnswerResult:
    try:
        response = post_question(client, item)
    except httpx.HTTPError as error:
        return error_result(item, f"request failed: {error}")
    if response.status_code != 200:
        return error_result(item, f"HTTP {response.status_code}: {response.text[:200]}")
    body = response.json()

    expected = expected_status(item)
    cited = cited_articles(body["citations"])
    expected_articles = [
        match.group(1)
        for ref in item["expected_articles"]
        if (match := EXPECTED_ARTICLE.search(ref))
    ]
    answer_lower = body["answer"].lower()

    return AnswerResult(
        id=item["id"],
        type=item["type"],
        expected_status=expected,
        status=body["status"],
        status_ok=status_ok(expected, body["status"]),
        citation_hit=bool(set(cited) & set(expected_articles)) if expected_articles else None,
        forbidden_found=[
            phrase for phrase in item.get("must_not_include", []) if phrase.lower() in answer_lower
        ],
        cited_articles=cited,
        citations=body["citations"],
        input_tokens=body["usage"]["inputTokens"],
        output_tokens=body["usage"]["outputTokens"],
        total_ms=body["timingsMs"]["total"],
        answer=body["answer"],
    )


def share(values: list[bool]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def summarize(results: list[AnswerResult]) -> dict:
    in_scope = [r for r in results if r.expected_status != "refused"]
    with_articles = [r for r in results if r.citation_hit is not None]
    latencies = sorted(r.total_ms for r in results if r.status != "error") or [0]
    return {
        "questions": len(results),
        "errors": sum(r.status == "error" for r in results),
        "status_accuracy": share([r.status_ok for r in results]),
        "refusal_recall": share(
            [r.status == "refused" for r in results if r.expected_status == "refused"]
        ),
        "false_refusals": sum(r.status == "refused" for r in in_scope),
        "full_answer_rate": share([r.status == "answered" for r in in_scope]),
        "partial_answers": sum(r.status == "partial" for r in in_scope),
        "answers_without_citations": sum(
            r.status in ("answered", "partial") and not r.citations for r in results
        ),
        "citation_hit_rate": share([bool(r.citation_hit) for r in with_articles]),
        "forbidden_content": sum(bool(r.forbidden_found) for r in results),
        "input_tokens": sum(r.input_tokens for r in results),
        "output_tokens": sum(r.output_tokens for r in results),
        "latency_ms_p50": int(statistics.median(latencies)),
        "latency_ms_p95": latencies[max(0, round(0.95 * len(latencies)) - 1)],
    }


def by_type(results: list[AnswerResult]) -> dict[str, dict]:
    groups: dict[str, list[AnswerResult]] = defaultdict(list)
    for r in results:
        groups[r.type].append(r)
    return {
        name: {
            "questions": len(group),
            "status_accuracy": share([r.status_ok for r in group]),
            "citation_hit_rate": share(
                [bool(r.citation_hit) for r in group if r.citation_hit is not None]
            ),
        }
        for name, group in sorted(groups.items())
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate /ask answers on the golden dataset.")
    parser.add_argument("--ids", nargs="*", help="Only these question ids")
    parser.add_argument("--workers", type=int, default=4, help="Parallel requests")
    parser.add_argument("--label", default="", help="Added to the result file name, e.g. haiku")
    args = parser.parse_args()

    items = [json.loads(line) for line in DATASET.read_text(encoding="utf-8").splitlines() if line]
    if args.ids:
        items = [item for item in items if item["id"] in set(args.ids)]

    with httpx.Client(base_url=settings.api_url) as client:
        try:
            client.get("/health", timeout=5).raise_for_status()
        except httpx.HTTPError as error:
            raise SystemExit(
                f"The API at {settings.api_url} is not ready ({error}). Start it with `pnpm dev`."
            ) from None
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(lambda item: evaluate_item(client, item), items))

    header = f"{'id':<14} {'type':<15} {'expected':<9} {'got':<9} {'status':<6} {'cites':<6}"
    print(f"\n{header} forbidden")
    for r in results:
        cites = "-" if r.citation_hit is None else ("ok" if r.citation_hit else "MISS")
        print(
            f"{r.id:<14} {r.type:<15} {r.expected_status:<9} {r.status:<9} "
            f"{'ok' if r.status_ok else 'FAIL':<6} {cites:<6} {', '.join(r.forbidden_found) or '-'}"
        )

    for r in results:
        if r.status == "error":
            print(f"  {r.id}: {r.answer}")

    summary = summarize(results)
    print()
    for name, value in summary.items():
        print(f"{name:<20} {value}")
    print("\nBy type:")
    for name, stats in by_type(results).items():
        print(f"  {name:<15} {stats}")

    if args.ids:
        print("\nPartial run (--ids): results not saved.")
        return
    if summary["errors"]:
        print(f"\n{summary['errors']} questions failed: results not saved.")
        return

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    run_at = datetime.now(UTC)
    suffix = f"_{args.label}" if args.label else ""
    out_path = RESULTS_DIR / f"{run_at:%Y-%m-%d}_answers{suffix}.json"
    out_path.write_text(
        json.dumps(
            {
                "run_at": run_at.isoformat(timespec="seconds"),
                "api_url": settings.api_url,
                "summary": summary,
                "by_type": by_type(results),
                "questions": [asdict(r) for r in results],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\nSaved {out_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
