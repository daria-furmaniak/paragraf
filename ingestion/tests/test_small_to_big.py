from ingestion.small_to_big import assemble_article

HEAD = "Kodeks pracy › DZIAŁ DRUGI › Art. 29"


def test_joins_paragraphs_under_one_heading():
    chunks = [(f"{HEAD} § 1\nPierwszy.", True), (f"{HEAD} § 1[1]\nDrugi.", False)]
    assert assemble_article(chunks, 1000) == f"{HEAD}\n§ 1. Pierwszy.\n§ 1[1]. Drugi."


def test_labels_only_first_part_of_split_paragraph():
    chunks = [(f"{HEAD} § 3\nCzęść 1.", False), (f"{HEAD} § 3\nCzęść 2.", True)]
    assert assemble_article(chunks, 1000) == f"{HEAD}\n§ 3. Część 1.\nCzęść 2."


def test_article_without_paragraphs():
    assert assemble_article([("X › Art. 2\nPracownikiem jest…", True)], 1000) == (
        "X › Art. 2\nPracownikiem jest…"
    )


def test_long_article_keeps_only_hits_with_gaps():
    chunks = [
        (f"{HEAD} § 1\n" + "a" * 50, False),
        (f"{HEAD} § 2\nTrafienie.", True),
        (f"{HEAD} § 3\n" + "b" * 50, False),
    ]
    assert assemble_article(chunks, 100) == f"{HEAD}\n[…]\n§ 2. Trafienie.\n[…]"
