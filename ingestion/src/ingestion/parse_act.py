"""Parse an act's PDF into structured, dated units (ADR-003).

Writes data/processed/<act>/units.jsonl and footnotes.json, both meant to be committed:
a change in parsing then shows up as a readable diff.

Usage (from the ingestion folder):
    uv run python -m ingestion.parse_act kodeks-pracy
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from ingestion.parsing.layout import Line, extract_lines
from ingestion.parsing.structure import ACT_START, FOOTNOTE, parse_structure
from ingestion.parsing.units import build_units, law_as_of, parse_footnotes

REPO_ROOT = Path(__file__).resolve().parents[3]


def act_title(lines: list[Line]) -> tuple[str, int]:
    """The act's short title (the line after its date) and the page where the act starts."""
    body = [line for line in lines if line.kind == "body"]
    start = next(i for i, line in enumerate(body) if line.text == ACT_START)
    title_line = body[start + 2]
    return FOOTNOTE.sub("", title_line.text).strip(), body[start].page


def parse_act(act_id: str) -> None:
    raw = REPO_ROOT / "data" / "raw" / act_id
    out = REPO_ROOT / "data" / "processed" / act_id
    lines = extract_lines(raw / "text.pdf")

    title, first_page = act_title(lines)
    as_of = law_as_of(lines)
    footnotes = parse_footnotes(lines, first_page)
    articles = parse_structure(lines)
    units = build_units(articles, footnotes, as_of, act_id, title)

    out.mkdir(parents=True, exist_ok=True)
    with (out / "units.jsonl").open("w", encoding="utf-8") as file:
        for unit in units:
            file.write(json.dumps(unit.to_dict(), ensure_ascii=False) + "\n")
    footnotes_file = {"law_as_of": as_of.isoformat(), "footnotes": footnotes}
    (out / "footnotes.json").write_text(
        json.dumps(footnotes_file, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    dated = Counter(
        "valid_from" if u.valid_from else "valid_to" for u in units if u.valid_from or u.valid_to
    )
    print(f"{title}, law as of {as_of}")
    repealed = sum(u.repealed for u in units)
    print(f"{len(articles)} articles -> {len(units)} units ({repealed} repealed)")
    print(f"Dated units: {dict(dated)}")
    print(f"Longest unit: {max(len(u.content) for u in units)} characters")
    print(f"Saved {out.relative_to(REPO_ROOT)}/units.jsonl and footnotes.json")


def main() -> None:
    parser = argparse.ArgumentParser(description="Parse an act's PDF into dated units.")
    parser.add_argument("act_id", help="Folder name in data/raw, e.g. kodeks-pracy")
    args = parser.parse_args()
    parse_act(args.act_id)


if __name__ == "__main__":
    main()
