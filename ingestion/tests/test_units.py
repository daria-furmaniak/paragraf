from datetime import date

import pytest

from ingestion.parsing.layout import Line
from ingestion.parsing.structure import parse_structure
from ingestion.parsing.units import (
    MAX_UNIT_CHARS,
    ParsingError,
    Unit,
    build_units,
    entry_into_force,
    law_as_of,
    parse_footnotes,
    split_long,
    validity,
)

NOVEMBER_5 = "2026-11-05"


def test_entry_into_force_follows_the_chain_of_footnotes() -> None:
    footnotes = {
        6: "W brzmieniu ustalonym przez … (Dz. U. poz. 1046), która wejdzie w życie z dniem "
        "5 listopada 2026 r.",
        29: "W brzmieniu ustalonym przez art. 1 pkt 5 ustawy, o której mowa w odnośniku 6.",
    }

    assert entry_into_force(29, footnotes) == date(2026, 11, 5)


def test_a_chain_without_a_date_stops_the_parsing() -> None:
    footnotes = {7: "Dodany przez art. 1 ustawy, o której mowa w odnośniku 8.", 8: "Bez daty."}

    with pytest.raises(ParsingError):
        entry_into_force(7, footnotes)


def test_changes_already_in_force_do_not_set_a_start_date() -> None:
    footnotes = {
        2: "W brzmieniu ustalonym przez …, która weszła w życie z dniem 13 grudnia 2025 r.",
    }

    assert validity([2], footnotes, as_of=date(2026, 8, 27)) == (None, None)


def test_split_long_repeats_the_opening_sentence() -> None:
    points = [f"{i}) " + "x" * 400 for i in range(1, 7)]
    parts = split_long("\n".join(["Pracodawca jest obowiązany w szczególności:", *points]))

    assert len(parts) > 1
    assert all(part.startswith("Pracodawca jest obowiązany") for part in parts)
    assert all(len(part) <= MAX_UNIT_CHARS for part in parts)


@pytest.fixture(scope="module")
def units(labour_code_lines: list[Line]) -> list[Unit]:
    footnotes = parse_footnotes(labour_code_lines, first_page=4)
    articles = parse_structure(labour_code_lines)
    return build_units(
        articles, footnotes, law_as_of(labour_code_lines), "kodeks-pracy", "Kodeks pracy"
    )


def pick(units: list[Unit], article: str, paragraph: str | None) -> list[Unit]:
    return [u for u in units if u.article == article and u.paragraph == paragraph]


def test_law_as_of_is_read_from_the_announcement(labour_code_lines: list[Line]) -> None:
    assert law_as_of(labour_code_lines) == date(2026, 8, 27)


def test_mobbing_definition_has_two_dated_wordings(units: list[Unit]) -> None:
    old, new = pick(units, "94[3]", "2")

    assert (old.valid_from, old.valid_to) == (None, NOVEMBER_5)
    assert (new.valid_from, new.valid_to) == (NOVEMBER_5, None)
    assert "długotrwałym" in old.text
    assert "długotrwałym" not in new.text


def test_paragraph_added_by_a_future_change_starts_on_its_date(units: list[Unit]) -> None:
    [added] = pick(units, "18[3a]", "4[1]")

    assert (added.valid_from, added.valid_to) == (NOVEMBER_5, None)


def test_a_point_level_footnote_does_not_date_the_whole_paragraph(units: list[Unit]) -> None:
    # Art. 94 lists the employer's duties; one point was added by the November change.
    assert all(u.valid_from is None for u in pick(units, "94", None))


def test_units_carry_their_context(units: list[Unit]) -> None:
    [notice] = pick(units, "36", "1")

    assert notice.content.startswith("Kodeks pracy › DZIAŁ DRUGI – Stosunek pracy › ")
    assert notice.content.splitlines()[0].endswith("› Art. 36 § 1")
    assert "3) 3 miesiące, jeżeli pracownik był zatrudniony co najmniej 3 lata." in notice.text


def test_units_are_unique_and_reasonably_short(units: list[Unit]) -> None:
    assert len({u.id for u in units}) == len(units)
    longest_text = max(len(u.text) for u in units if u.part > 1 or u.paragraph)

    assert longest_text <= MAX_UNIT_CHARS + 300
