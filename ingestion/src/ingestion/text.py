"""Text normalization shared by indexing and evaluation."""

import re

PAGE_MARKER = re.compile(r"^===== page \d+ =====$", re.MULTILINE)
PAGE_HEADER = re.compile(r"^Dziennik Ustaw – \d+ – Poz\. \d+$", re.MULTILINE)
LINE_BREAK_HYPHEN = re.compile(r"(\w)-\n(\w)")
WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Remove page markers and headers, re-join hyphenated words, collapse whitespace.

    Used to compare texts, not to change what is stored or shown.
    """
    text = PAGE_MARKER.sub("", text)
    text = PAGE_HEADER.sub("", text)
    text = LINE_BREAK_HYPHEN.sub(r"\1\2", text)
    return WHITESPACE.sub(" ", text).strip()
