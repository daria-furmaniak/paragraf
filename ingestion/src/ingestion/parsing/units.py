"""Validity dates and chunks: turn the parsed act into searchable units (ADR-003).

Each unit is one paragraph, or one article without paragraphs. Long paragraphs are
split by points. Every unit carries the dates between which its wording is in force:

- "W tym brzmieniu obowiązuje do wejścia w życie zmiany, o której mowa w odnośniku N"
  -> valid_to = the date the change from footnote N enters into force,
- "W brzmieniu ustalonym przez …" / "Dodany przez …" an act that enters into force after
  the consolidated text's "law as of" date -> valid_from = that date.

Dates are found by following "ustawy, o której mowa w odnośniku N" to a footnote that
says when the act enters into force. A chain without a date stops the parsing.
"""

import re
from dataclasses import asdict, dataclass
from datetime import date

from ingestion.parsing.layout import Line, join_hyphenated
from ingestion.parsing.structure import Article, Paragraph

MONTHS = {
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6,
    "lipca": 7, "sierpnia": 8, "września": 9, "października": 10, "listopada": 11, "grudnia": 12,
}  # fmt: skip
DATE = r"(\d{1,2}) (" + "|".join(MONTHS) + r") (\d{4}) r\."
ENTRY_INTO_FORCE = re.compile(r"(?:wejdzie|weszła|wchodzi) w życie z dniem " + DATE)
SAME_ACT_AS = re.compile(r"ustawy, o której mowa w odnośniku (\d+)")
IN_FORCE_UNTIL = re.compile(
    r"^W tym brzmieniu obowiązuje do wejścia w życie zmiany, o której mowa w odnośniku (\d+)"
)
CHANGED_BY = re.compile(r"^(W brzmieniu ustalonym|Dodany|Dodana|Dodane) przez ")
LAW_AS_OF = re.compile(r"stanu prawnego na dzień " + DATE)
FOOTNOTE_START = re.compile(r"^\{\{fn:(\d+)\}\}\s*(.*)$")
POINT_START = re.compile(r"^\d+[a-z]?\) ")
MAX_UNIT_CHARS = 1500


class ParsingError(ValueError):
    pass


@dataclass
class Unit:
    id: str
    act_id: str
    article: str
    paragraph: str | None
    part: int
    heading_path: list[str]
    text: str
    content: str
    footnotes: list[int]
    inline_footnotes: list[int]
    page_start: int
    page_end: int
    repealed: bool
    valid_from: str | None
    valid_to: str | None

    def to_dict(self) -> dict:
        return asdict(self)


def _date(match: re.Match[str]) -> date:
    day, month, year = match.groups()
    return date(int(year), MONTHS[month], int(day))


def parse_footnotes(lines: list[Line], first_page: int) -> dict[int, str]:
    """Footnotes of the attachment (the act), keyed by number."""
    texts = join_hyphenated(
        [line.text for line in lines if line.kind == "footnote" and line.page >= first_page]
    )
    footnotes: dict[int, str] = {}
    current: int | None = None
    for text in texts:
        if match := FOOTNOTE_START.match(text):
            current = int(match.group(1))
            footnotes[current] = match.group(2)
        elif current is not None:
            footnotes[current] += " " + text
    return footnotes


def law_as_of(lines: list[Line]) -> date:
    """The "law as of" date stated in the announcement before the act."""
    announcement = " ".join(line.text for line in lines if line.page <= 3)
    if not (match := LAW_AS_OF.search(announcement)):
        raise ParsingError("The announcement does not state the 'law as of' date")
    return _date(match)


def entry_into_force(number: int, footnotes: dict[int, str], seen: tuple[int, ...] = ()) -> date:
    text = footnotes.get(number)
    if text is None or number in seen:
        raise ParsingError(f"Footnote {number} cannot be resolved to a date")
    if match := ENTRY_INTO_FORCE.search(text):
        return _date(match)
    if match := SAME_ACT_AS.search(text):
        return entry_into_force(int(match.group(1)), footnotes, (*seen, number))
    raise ParsingError(f"Footnote {number} does not say when the change enters into force")


def validity(
    scope_footnotes: list[int], footnotes: dict[int, str], as_of: date
) -> tuple[date | None, date | None]:
    valid_from: date | None = None
    valid_to: date | None = None
    for number in scope_footnotes:
        text = footnotes[number]
        if match := IN_FORCE_UNTIL.match(text):
            end = entry_into_force(int(match.group(1)), footnotes)
            valid_to = min(valid_to, end) if valid_to else end
        elif CHANGED_BY.match(text):
            start = entry_into_force(number, footnotes)
            if start > as_of:
                valid_from = max(valid_from, start) if valid_from else start
    return valid_from, valid_to


def split_long(text: str) -> list[str]:
    """Split a long paragraph by points, repeating its opening sentence in each part."""
    if len(text) <= MAX_UNIT_CHARS:
        return [text]
    lines = text.split("\n")
    intro = [line for line in lines if not POINT_START.match(line)][:1]
    points = lines[len(intro) :]
    if not points:
        return [text]

    parts: list[list[str]] = [[]]
    for point in points:
        size = sum(len(line) + 1 for line in intro + parts[-1])
        if parts[-1] and size + len(point) > MAX_UNIT_CHARS:
            parts.append([])
        parts[-1].append(point)
    return ["\n".join(intro + part) for part in parts]


def _label(article: Article, paragraph: Paragraph) -> str:
    label = f"Art. {article.number}"
    return f"{label} § {paragraph.number}" if paragraph.number else label


def build_units(
    articles: list[Article],
    footnotes: dict[int, str],
    as_of: date,
    act_id: str,
    act_title: str,
) -> list[Unit]:
    units: list[Unit] = []
    seen_ids: dict[str, int] = {}
    for article in articles:
        article_from, article_to = validity(article.footnotes, footnotes, as_of)
        for paragraph in article.paragraphs:
            paragraph_from, paragraph_to = validity(paragraph.footnotes, footnotes, as_of)
            starts = [d for d in (article_from, paragraph_from) if d]
            ends = [d for d in (article_to, paragraph_to) if d]
            valid_from = max(starts) if starts else None
            valid_to = min(ends) if ends else None

            base_id = f"{act_id}:art-{article.number}:par-{paragraph.number or '-'}"
            version = seen_ids.get(base_id, 0) + 1
            seen_ids[base_id] = version
            header = " › ".join([act_title, *article.heading_path, _label(article, paragraph)])

            for part, text in enumerate(split_long(paragraph.text), start=1):
                units.append(
                    Unit(
                        id=f"{base_id}:v{version}:p{part}",
                        act_id=act_id,
                        article=article.number,
                        paragraph=paragraph.number,
                        part=part,
                        heading_path=article.heading_path,
                        text=text,
                        content=f"{header}\n{text}",
                        footnotes=sorted({*article.footnotes, *paragraph.footnotes}),
                        inline_footnotes=paragraph.inline_footnotes,
                        page_start=paragraph.page_start or article.page_start,
                        page_end=paragraph.page_end or article.page_end,
                        repealed=paragraph.repealed or article.repealed,
                        valid_from=valid_from.isoformat() if valid_from else None,
                        valid_to=valid_to.isoformat() if valid_to else None,
                    )
                )
    return units
