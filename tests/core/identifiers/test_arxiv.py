from datacite_enrichment.core.identifiers.arxiv import arxiv_id_to_doi


def test_arxiv_id_to_doi_with_prefix():
    result = arxiv_id_to_doi("arXiv:2302.11569")
    assert result == "10.48550/arxiv.2302.11569"


def test_arxiv_id_to_doi_bare():
    result = arxiv_id_to_doi("2302.11569")
    assert result == "10.48550/arxiv.2302.11569"


def test_arxiv_id_to_doi_with_version():
    result = arxiv_id_to_doi("2302.11569v2")
    assert result == "10.48550/arxiv.2302.11569v2"


def test_arxiv_id_to_doi_old_style():
    result = arxiv_id_to_doi("hep-th/9901001")
    assert result == "10.48550/arxiv.hep-th/9901001"


def test_arxiv_id_to_doi_invalid():
    assert arxiv_id_to_doi("not-an-arxiv-id") is None
    assert arxiv_id_to_doi("") is None
