"""Layout layer: turn a Dziennik Ustaw PDF into classified text lines.

The consolidated texts use stable typesetting (see ADR-003):
- body text at 10 pt (12 pt for the act's title),
- footnotes at 9 pt, always below the body text,
- superscripts at 6-6.5 pt: inserted article or paragraph numbers ("[18]")
  and footnote markers ("28)"),
- a page header "Dziennik Ustaw – N – Poz. M" at the top of every page.

Footnote markers are rewritten as "{{fn:28}}" so later stages can tell them apart
from numbered points, which look the same ("28)") in plain text.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pdfplumber

LineKind = Literal["body", "footnote", "meta"]

PAGE_HEADER = re.compile(r"^Dziennik Ustaw – \d+ – Poz\. \d+$")
SUPERSCRIPT_MAX_SIZE = 7.0
FOOTNOTE_SIZE = (8.5, 9.5)
BODY_MIN_SIZE = 9.5
SAME_LINE_TOLERANCE = 2.0
GLUE_GAP = 1.0
FOOTNOTE_MARKER = re.compile(r"^(\d+)\)$")
HYPHENATED_END = re.compile(r"[a-ząćęłńóśźż]-$")
LOWERCASE_START = re.compile(r"^[a-ząćęłńóśźż]")


@dataclass(frozen=True)
class Line:
    page: int
    top: float
    kind: LineKind
    text: str


def _group_into_lines(words: list[dict]) -> list[list[dict]]:
    """Group words that share a baseline; superscripts sit slightly higher."""
    lines: list[list[dict]] = []
    for word in sorted(words, key=lambda w: (w["top"], w["x0"])):
        for line in lines:
            if (
                abs(line[0]["bottom"] - word["bottom"]) <= 5
                and abs(min(w["top"] for w in line) - word["top"]) <= SAME_LINE_TOLERANCE + 1
            ):
                line.append(word)
                break
        else:
            lines.append([word])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def _render(words: list[dict]) -> str:
    parts: list[str] = []
    previous: dict | None = None
    for word in words:
        text = word["text"]
        if word["size"] < SUPERSCRIPT_MAX_SIZE and (match := FOOTNOTE_MARKER.match(text)):
            text = f"{{{{fn:{match.group(1)}}}}}"
        if previous is not None and word["x0"] - previous["x1"] >= GLUE_GAP:
            parts.append(" ")
        parts.append(text)
        previous = word
    return "".join(parts)


def _classify(words: list[dict]) -> LineKind:
    regular = [w for w in words if w["size"] >= SUPERSCRIPT_MAX_SIZE]
    if not regular:
        return "meta"
    size = max(regular, key=lambda w: len(w["text"]))["size"]
    if size >= BODY_MIN_SIZE:
        return "body"
    if FOOTNOTE_SIZE[0] <= size < FOOTNOTE_SIZE[1]:
        return "footnote"
    return "meta"


def extract_lines(pdf_path: Path) -> list[Line]:
    """Return every text line of the PDF, without page headers, classified by kind."""
    result: list[Line] = []
    with pdfplumber.open(pdf_path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(extra_attrs=["size"])
            for words_in_line in _group_into_lines(words):
                text = _render(words_in_line)
                if PAGE_HEADER.match(text):
                    continue
                result.append(
                    Line(number, round(words_in_line[0]["top"], 1), _classify(words_in_line), text)
                )
    return result


def join_hyphenated(lines: list[str]) -> list[str]:
    """Re-join words hyphenated at line ends ("okreś-" + "lony" -> "określony")."""
    joined: list[str] = []
    for line in lines:
        if joined and HYPHENATED_END.search(joined[-1]) and LOWERCASE_START.match(line):
            joined[-1] = joined[-1][:-1] + line
        else:
            joined.append(line)
    return joined


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Show the classified lines of a PDF page.")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--page", type=int, required=True)
    args = parser.parse_args()
    for line in extract_lines(args.pdf):
        if line.page == args.page:
            print(f"{line.kind:<8} {line.text}")


if __name__ == "__main__":
    main()
