"""Chunking strategies for legal acts.

Stage 1 uses a deliberately naive strategy: fixed-size character windows with overlap,
applied to the raw extracted text. It ignores the structure of the act on purpose, so it
can serve as the baseline for structure-aware chunking in stage 2.
"""

import re
from dataclasses import dataclass

PAGE_MARKER = re.compile(r"^===== page (\d+) =====$", re.MULTILINE)


@dataclass(frozen=True)
class Chunk:
    index: int
    content: str
    page_start: int
    page_end: int


def split_pages(text: str) -> tuple[str, list[tuple[int, int]]]:
    """Remove page markers and return the plain text plus (offset, page) pairs.

    Each pair says that the page with that number starts at that character offset.
    """
    parts: list[str] = []
    page_offsets: list[tuple[int, int]] = []
    offset = 0
    matches = list(PAGE_MARKER.finditer(text))

    for i, match in enumerate(matches):
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        page_text = text[start:end].strip("\n") + "\n"
        page_offsets.append((offset, int(match.group(1))))
        parts.append(page_text)
        offset += len(page_text)

    if not matches:
        return text, [(0, 1)]
    return "".join(parts), page_offsets


def page_at(offset: int, page_offsets: list[tuple[int, int]]) -> int:
    page = page_offsets[0][1]
    for start, number in page_offsets:
        if start > offset:
            break
        page = number
    return page


def fixed_size_chunks(text: str, size: int = 1000, overlap: int = 200) -> list[Chunk]:
    """Split text into windows of `size` characters, each overlapping the previous one."""
    if size <= 0 or not 0 <= overlap < size:
        raise ValueError("size must be positive and overlap must be in [0, size)")

    plain, page_offsets = split_pages(text)
    chunks: list[Chunk] = []
    step = size - overlap
    start = 0

    while start < len(plain):
        end = min(start + size, len(plain))
        content = plain[start:end].strip()
        if content:
            chunks.append(
                Chunk(
                    index=len(chunks),
                    content=content,
                    page_start=page_at(start, page_offsets),
                    page_end=page_at(end - 1, page_offsets),
                )
            )
        if end == len(plain):
            break
        start += step

    return chunks
