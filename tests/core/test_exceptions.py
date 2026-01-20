from datacite_enrichment.core.exceptions import (
    EnrichmentError,
    NameMatchingError,
    IdentifierError,
    UrlExtractionError,
    RecordStreamingError,
)


def test_enrichment_error_is_base_exception():
    err = EnrichmentError("test")
    assert isinstance(err, Exception)
    assert str(err) == "test"


def test_name_matching_error_inherits_from_enrichment_error():
    err = NameMatchingError("name error")
    assert isinstance(err, EnrichmentError)


def test_identifier_error_inherits_from_enrichment_error():
    err = IdentifierError("id error")
    assert isinstance(err, EnrichmentError)


def test_url_extraction_error_inherits_from_enrichment_error():
    err = UrlExtractionError("url error")
    assert isinstance(err, EnrichmentError)


def test_record_streaming_error_inherits_from_enrichment_error():
    err = RecordStreamingError("stream error")
    assert isinstance(err, EnrichmentError)
