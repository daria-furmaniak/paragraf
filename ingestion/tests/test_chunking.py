import pytest

from ingestion.chunking import fixed_size_chunks, split_pages

SAMPLE = "===== page 1 =====\nAAAAAAAAAA\n\n===== page 2 =====\nBBBBBBBBBB\n"


def test_split_pages_removes_markers_and_records_offsets() -> None:
    plain, offsets = split_pages(SAMPLE)

    assert "=====" not in plain
    assert offsets == [(0, 1), (11, 2)]


def test_chunks_overlap_and_cover_the_whole_text() -> None:
    chunks = fixed_size_chunks(SAMPLE, size=8, overlap=3)

    assert chunks[0].content == "AAAAAAAA"
    assert chunks[1].content.startswith("AAA")
    assert chunks[-1].content.endswith("BBBB")
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))


def test_chunks_know_their_pages() -> None:
    chunks = fixed_size_chunks(SAMPLE, size=8, overlap=3)

    assert chunks[0].page_start == 1
    assert chunks[-1].page_end == 2
    assert any(c.page_start == 1 and c.page_end == 2 for c in chunks)


@pytest.mark.parametrize(("size", "overlap"), [(0, 0), (10, 10), (10, -1)])
def test_invalid_parameters_are_rejected(size: int, overlap: int) -> None:
    with pytest.raises(ValueError):
        fixed_size_chunks(SAMPLE, size=size, overlap=overlap)
