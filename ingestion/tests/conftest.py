from pathlib import Path

import pytest

from ingestion.parsing.layout import Line, extract_lines

LABOUR_CODE_PDF = Path(__file__).resolve().parents[2] / "data" / "raw" / "kodeks-pracy" / "text.pdf"


@pytest.fixture(scope="session")
def labour_code_lines() -> list[Line]:
    """The Labour Code PDF read once per test run (it takes about 10 seconds)."""
    return extract_lines(LABOUR_CODE_PDF)
