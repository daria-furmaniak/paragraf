"""Structure layer: build the tree of an act from its body lines.

Part (dział) -> chapter (rozdział) -> section (oddział) -> article -> paragraph (§).
Points, letters and indents stay inside the paragraph text, one per line.
Footnote markers ("{{fn:28}}") are removed from the text and recorded on the unit
they belong to:
- right after an article number -> `Article.footnotes` (the whole article, e.g. its wording),
- right after a paragraph number -> `Paragraph.footnotes` (the whole paragraph),
- anywhere else -> `Paragraph.inline_footnotes` (a sentence or a point inside it).
"""

import re
from dataclasses import dataclass, field

from ingestion.parsing.layout import HYPHENATED_END, LOWERCASE_START, Line

FOOTNOTE = re.compile(r"\{\{fn:(\d+)\}\}")
NUMBER = r"\d+(?:\[[0-9a-z]+\])?"
ARTICLE_START = re.compile(rf"^Art\. ({NUMBER}(?:–{NUMBER})?)\.((?:\{{\{{fn:\d+\}}\}})*)\s*(.*)$")
PARAGRAPH_START = re.compile(rf"^§ ({NUMBER})\.((?:\{{\{{fn:\d+\}}\}})*)\s*(.*)$")
HEADING = re.compile(r"^(DZIAŁ|Rozdział|Oddział) (.+)$")
ITEM_START = re.compile(r"^(\d+[a-z]?\)|[a-z]\)|– )")
REPEALED = re.compile(r"^\((uchylony|uchylona|uchylone)\)\.?$")
ACT_START = "USTAWA"
BODY_START = re.compile(r"^(Preambuła|DZIAŁ )")
LOWER_LEVELS = {"DZIAŁ": ("Rozdział", "Oddział"), "Rozdział": ("Oddział",)}


@dataclass
class Paragraph:
    number: str | None
    text: str = ""
    footnotes: list[int] = field(default_factory=list)
    inline_footnotes: list[int] = field(default_factory=list)
    page_start: int = 0
    page_end: int = 0

    @property
    def repealed(self) -> bool:
        return bool(REPEALED.match(self.text.strip()))


@dataclass
class Article:
    number: str
    heading_path: list[str]
    footnotes: list[int] = field(default_factory=list)
    paragraphs: list[Paragraph] = field(default_factory=list)
    page_start: int = 0
    page_end: int = 0

    @property
    def repealed(self) -> bool:
        return all(p.repealed or not p.text.strip() for p in self.paragraphs)


@dataclass
class LogicalLine:
    text: str
    page_start: int
    page_end: int


def logical_lines(lines: list[Line]) -> list[LogicalLine]:
    """Body lines of the act itself, with words split across lines re-joined."""
    body = [line for line in lines if line.kind == "body"]
    start = next(i for i, line in enumerate(body) if line.text == ACT_START)
    body = body[start:]
    start = next(i for i, line in enumerate(body) if BODY_START.match(line.text))

    result: list[LogicalLine] = []
    for line in body[start:]:
        continues_word = result and HYPHENATED_END.search(result[-1].text)
        if continues_word and LOWERCASE_START.match(line.text):
            previous = result[-1]
            previous.text = previous.text[:-1] + line.text
            previous.page_end = line.page
        else:
            result.append(LogicalLine(line.text, line.page, line.page))
    return result


def _markers(text: str) -> list[int]:
    return [int(number) for number in FOOTNOTE.findall(text)]


def _append(paragraph: Paragraph, text: str, line: LogicalLine) -> None:
    paragraph.inline_footnotes.extend(_markers(text))
    clean = FOOTNOTE.sub("", text).strip()
    if clean:
        if not paragraph.text:
            paragraph.text = clean
        elif ITEM_START.match(clean):
            paragraph.text += "\n" + clean
        else:
            paragraph.text += " " + clean
    paragraph.page_end = line.page_end


def parse_structure(lines: list[Line]) -> list[Article]:
    articles: list[Article] = []
    headings: dict[str, str] = {}
    pending_heading: str | None = None
    current: Paragraph | None = None

    def heading_path() -> list[str]:
        levels = ("DZIAŁ", "Rozdział", "Oddział")
        return [headings[level] for level in levels if level in headings]

    for line in logical_lines(lines):
        text = line.text

        if match := HEADING.match(text):
            level = match.group(1)
            headings[level] = text
            # A new part or chapter resets the levels below it.
            for lower in LOWER_LEVELS.get(level, ()):
                headings.pop(lower, None)
            pending_heading = level
            current = None
            continue

        if match := ARTICLE_START.match(text):
            pending_heading = None
            article = Article(
                number=match.group(1),
                heading_path=heading_path(),
                footnotes=_markers(match.group(2)),
                page_start=line.page_start,
                page_end=line.page_end,
            )
            articles.append(article)
            rest = match.group(3)
            if paragraph_match := PARAGRAPH_START.match(rest):
                current = Paragraph(paragraph_match.group(1), page_start=line.page_start)
                current.footnotes.extend(_markers(paragraph_match.group(2)))
                rest = paragraph_match.group(3)
            else:
                current = Paragraph(None, page_start=line.page_start)
            article.paragraphs.append(current)
            _append(current, rest, line)
            continue

        if pending_heading is not None:
            # Title lines of the last heading (titles can wrap onto a second line).
            separator = " – " if " – " not in headings[pending_heading] else " "
            headings[pending_heading] += separator + FOOTNOTE.sub("", text)
            continue

        if not articles:
            continue

        article = articles[-1]
        article.page_end = line.page_end
        if match := PARAGRAPH_START.match(text):
            current = Paragraph(match.group(1), page_start=line.page_start)
            current.footnotes.extend(_markers(match.group(2)))
            article.paragraphs.append(current)
            _append(current, match.group(3), line)
        elif current is not None:
            _append(current, text, line)

    # Drop the empty opening paragraph when an article starts directly with "§ 1."
    for article in articles:
        article.paragraphs = [
            p
            for p in article.paragraphs
            if p.text or p.number is not None or p.footnotes or p.inline_footnotes
        ] or article.paragraphs[:1]
    return articles
