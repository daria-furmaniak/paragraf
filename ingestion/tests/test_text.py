from ingestion.evaluate_retrieval import article_spans, locate, overlaps
from ingestion.text import normalize


def test_normalize_removes_headers_markers_and_hyphenation() -> None:
    raw = "===== page 2 =====\nDziennik Ustaw – 2 – Poz. 1245\nokreś-\nlony  czas\npracy"

    assert normalize(raw) == "określony czas pracy"


def test_article_spans_start_at_the_attachment_and_keep_both_wordings() -> None:
    text = (
        "Art. 5. Quoted article of another act. "
        "Załącznik do obwieszczenia "
        "Art. 36. § 1. Notice periods. "
        "Art. 94[3].28) § 1. Old wording. "
        "Art. 94[3].29) § 1. New wording. "
        "Art. 95. End."
    )

    spans = article_spans(text)

    assert "5" not in spans
    assert len(spans["36"]) == 1
    assert len(spans["94[3]"]) == 2


def test_locate_and_overlaps() -> None:
    full = (
        "x" * 100
        + "Art. 36. § 1. Okres wypowiedzenia umowy o pracę wynosi trzy miesiące."
        + "y" * 100
    )
    chunk = "Art. 36. § 1. Okres wypowiedzenia umowy o pracę wynosi trzy miesiące."

    span = locate(chunk, full)

    assert span == (100, 100 + len(chunk))
    assert overlaps(span, [(90, 120)])
    assert not overlaps(span, [(0, 50)])
