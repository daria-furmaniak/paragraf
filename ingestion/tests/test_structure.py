import re

import pytest

from ingestion.parsing.layout import Line
from ingestion.parsing.structure import Article, parse_structure


@pytest.fixture(scope="module")
def articles(labour_code_lines: list[Line]) -> list[Article]:
    return parse_structure(labour_code_lines)


def find(articles: list[Article], number: str) -> list[Article]:
    return [article for article in articles if article.number == number]


def sort_key(number: str) -> tuple[int, int, str]:
    match = re.match(r"(\d+)(?:\[(\d+)([a-z]*)\])?$", number.split("–")[0])
    assert match, number
    return int(match.group(1)), int(match.group(2) or 0), match.group(3)


def test_all_articles_are_found_in_order(articles: list[Article]) -> None:
    assert len(articles) == 487
    for previous, current in zip(articles, articles[1:], strict=False):
        assert sort_key(current.number) >= sort_key(previous.number)
        if current.number == previous.number:
            # The same article twice is only allowed for two wordings, marked by footnotes.
            assert previous.footnotes and current.footnotes


def test_text_is_clean(articles: list[Article]) -> None:
    text = " ".join(p.text for a in articles for p in a.paragraphs)

    assert "{{fn:" not in text
    assert "Dziennik Ustaw –" not in text
    assert not any("{{fn:" in heading for a in articles for heading in a.heading_path)


def test_notice_periods_stay_in_one_paragraph(articles: list[Article]) -> None:
    [article] = find(articles, "36")
    paragraph = article.paragraphs[0]

    assert paragraph.number == "1"
    shortest = "1) 2 tygodnie, jeżeli pracownik był zatrudniony krócej niż 6 miesięcy;"
    longest = "3) 3 miesiące, jeżeli pracownik był zatrudniony co najmniej 3 lata."

    assert shortest in paragraph.text
    assert longest in paragraph.text


def test_mobbing_article_has_two_wordings(articles: list[Article]) -> None:
    old, new = find(articles, "94[3]")

    assert old.footnotes == [28]
    assert new.footnotes == [29]
    assert "uporczywym i długotrwałym nękaniu" in old.paragraphs[1].text
    assert new.paragraphs[1].text == (
        "Mobbing oznacza zachowania polegające na uporczywym nękaniu pracownika."
    )


def test_paragraph_level_wordings_are_kept_apart(articles: list[Article]) -> None:
    [article] = find(articles, "18[3a]")
    wordings = [p for p in article.paragraphs if p.number == "2"]

    assert [p.footnotes for p in wordings] == [[5], [6]]
    assert "obiektywnie uzasadnione" in wordings[1].text
    assert "obiektywnie uzasadnione" not in wordings[0].text


def test_heading_path_and_repealed_articles(articles: list[Article]) -> None:
    [remote_work] = find(articles, "67[18]")
    [repealed] = find(articles, "12")

    assert remote_work.heading_path[-1] == "Rozdział IIc – Praca zdalna"
    assert repealed.repealed
    assert not remote_work.repealed
