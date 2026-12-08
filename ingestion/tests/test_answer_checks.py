from ingestion.evaluate_answers import cited_articles, expected_status, status_ok


def test_cited_articles_handles_the_formats_the_model_uses() -> None:
    citations = [
        {"source": 1, "article": "Art. 152. § 1 i § 2"},
        {"source": 2, "article": "art. 94[3] § 2, § 3"},
        {"source": 3, "article": "art. 302[1]–302[2]"},
        {"source": 4, "article": "art. 152 § 1"},
    ]

    assert cited_articles(citations) == ["152", "94[3]", "302[1]"]


def test_expected_status_follows_the_question_type() -> None:
    assert expected_status({"must_refuse": True, "type": "out_of_scope"}) == "refused"
    assert expected_status({"must_refuse": False, "type": "scope_boundary"}) == "partial"
    assert expected_status({"must_refuse": False, "type": "trap"}) == "answered"


def test_status_ok_accepts_honest_partial_answers_but_not_wrong_refusals() -> None:
    assert status_ok("answered", "partial")
    assert not status_ok("answered", "refused")
    assert not status_ok("refused", "answered")
    assert status_ok("partial", "answered")


def test_cited_articles_reads_superscript_article_numbers() -> None:
    citations = [
        {"source": 1, "article": "art. 94³ § 2"},
        {"source": 2, "article": "Art. 29² § 1"},
        {"source": 3, "article": "art. 18³ᵈ § 2"},
        {"source": 4, "article": "art. 67¹⁸"},
    ]

    assert cited_articles(citations) == ["94[3]", "29[2]", "18[3d]", "67[18]"]
