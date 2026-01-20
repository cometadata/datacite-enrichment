from datacite_enrichment.core.identifiers.doi import (
    normalize_doi,
    is_valid_doi,
    extract_doi_with_pattern,
)


def test_normalize_doi_removes_https_prefix():
    assert normalize_doi("https://doi.org/10.1234/test") == "10.1234/test"


def test_normalize_doi_removes_http_prefix():
    assert normalize_doi("http://doi.org/10.1234/test") == "10.1234/test"


def test_normalize_doi_removes_doi_prefix():
    assert normalize_doi("doi:10.1234/test") == "10.1234/test"


def test_normalize_doi_lowercases():
    assert normalize_doi("10.1234/TEST") == "10.1234/test"


def test_normalize_doi_handles_empty():
    assert normalize_doi("") == ""


def test_is_valid_doi_valid():
    assert is_valid_doi("10.1234/test") is True
    assert is_valid_doi("10.12345/test.123") is True


def test_is_valid_doi_invalid():
    assert is_valid_doi("not-a-doi") is False
    assert is_valid_doi("") is False
    assert is_valid_doi("11.1234/test") is False  # Wrong prefix


def test_extract_doi_with_pattern():
    result = extract_doi_with_pattern(
        "PMC12345",
        r"PMC(\d+)",
        "10.1234/pmc.{}"
    )
    assert result == "10.1234/pmc.12345"


def test_extract_doi_with_pattern_no_match():
    result = extract_doi_with_pattern("NOTPMC", r"PMC(\d+)", "10.1234/pmc.{}")
    assert result is None
