from datacite_enrichment.core.enrichment.record import (
    NameIdentifier,
    Affiliation,
    Source,
    ProcessResource,
    EnrichmentRecord,
    EnrichmentBatch,
)


def test_name_identifier_to_dict():
    ni = NameIdentifier(
        name_identifier="0000-0001-2345-6789",
        name_identifier_scheme="ORCID",
        scheme_uri="https://orcid.org",
    )
    result = ni.to_dict()
    assert result["nameIdentifier"] == "0000-0001-2345-6789"
    assert result["nameIdentifierScheme"] == "ORCID"
    assert result["schemeURI"] == "https://orcid.org"


def test_affiliation_to_dict():
    aff = Affiliation(
        name="Example University",
        affiliation_identifier="https://ror.org/123",
        affiliation_identifier_scheme="ROR",
    )
    result = aff.to_dict()
    assert result["name"] == "Example University"
    assert result["affiliationIdentifier"] == "https://ror.org/123"


def test_source_to_dict():
    source = Source(name="OpenAlex", contributor_type="Producer")
    result = source.to_dict()
    assert result["name"] == "OpenAlex"
    assert result["contributorType"] == "Producer"


def test_enrichment_record_to_dict():
    record = EnrichmentRecord(
        doi="10.1234/test",
        sources=[Source(name="Test", contributor_type="Producer")],
        process_resources=[],
        action="insert_child",
        field="relatedIdentifiers",
        enriched_value={"relatedIdentifier": "10.5678/other"},
    )
    result = record.to_dict()
    assert result["doi"] == "10.1234/test"
    assert result["action"] == "insert_child"
    assert result["field"] == "relatedIdentifiers"


def test_enrichment_record_to_json():
    record = EnrichmentRecord(
        doi="10.1234/test",
        sources=[Source(name="Test", contributor_type="Producer")],
        process_resources=[],
        action="insert_child",
        field="relatedIdentifiers",
    )
    json_str = record.to_json()
    assert '"doi": "10.1234/test"' in json_str
