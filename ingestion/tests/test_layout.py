import re
from pathlib import Path

import pytest

from ingestion.parsing.layout import Line, _render, extract_lines, join_hyphenated

LABOUR_CODE_PDF = Path(__file__).resolve().parents[2] / "data" / "raw" / "kodeks-pracy" / "text.pdf"
MARKER = re.compile(r"\{\{fn:(\d+)\}\}")


def word(text: str, x0: float, x1: float, size: float = 9.96) -> dict:
    return {"text": text, "x0": x0, "x1": x1, "size": size, "top": 0.0, "bottom": 10.0}


def test_render_glues_superscripts_and_marks_footnotes() -> None:
    words = [
        word("Art.", 72.0, 89.5),
        word("94", 92.1, 102.1),
        word("[3]", 102.1, 109.7, size=6.5),
        word(".", 109.7, 112.2),
        word("28)", 112.1, 120.7, size=6.5),
        word("§", 123.3, 128.2),
    ]

    assert _render(words) == "Art. 94[3].{{fn:28}} §"


def test_render_keeps_numbered_points_in_body_size() -> None:
    assert _render([word("28)", 51.0, 59.0), word("dyrektywy", 62.0, 100.0)]) == "28) dyrektywy"


def test_join_hyphenated_rejoins_words_split_at_line_end() -> None:
    lines = ["okres próbny okreś-", "lony w umowie", "Kodeks pracy –", "Art. 2."]

    assert join_hyphenated(lines) == [
        "okres próbny określony w umowie",
        "Kodeks pracy –",
        "Art. 2.",
    ]


@pytest.fixture(scope="module")
def lines() -> list[Line]:
    return extract_lines(LABOUR_CODE_PDF)


@pytest.fixture(scope="module")
def attachment(lines: list[Line]) -> list[Line]:
    return [line for line in lines if line.page >= 4]


def test_page_headers_are_removed(lines: list[Line]) -> None:
    assert not any(line.text.startswith("Dziennik Ustaw –") for line in lines)


def test_every_footnote_marker_has_exactly_one_footnote(attachment: list[Line]) -> None:
    markers = {
        int(number)
        for line in attachment
        if line.kind == "body"
        for number in MARKER.findall(line.text)
    }
    starts = [
        int(match.group(1))
        for line in attachment
        if line.kind == "footnote" and (match := MARKER.match(line.text))
    ]

    assert len(starts) == len(set(starts))
    assert markers == set(starts)


def test_versioned_article_keeps_its_number_and_footnote(attachment: list[Line]) -> None:
    texts = [line.text for line in attachment]

    heading = "Art. 94[3].{{fn:28}} § 1. Pracodawca jest obowiązany przeciwdziałać mobbingowi."
    footnote = (
        "{{fn:28}} W tym brzmieniu obowiązuje do wejścia w życie zmiany, "
        "o której mowa w odnośniku 29."
    )

    assert heading in texts
    assert footnote in texts


def test_inserted_article_numbers_are_kept(attachment: list[Line]) -> None:
    assert any(line.text.startswith("Art. 67[18]. ") for line in attachment)


def test_no_body_line_ends_with_a_split_word_after_joining(attachment: list[Line]) -> None:
    body = join_hyphenated([line.text for line in attachment if line.kind == "body"])

    assert not [line for line in body if re.search(r"[a-ząćęłńóśźż]-$", line)]
