"""Tests for enrichment record dataclasses."""

from datacite_enrichment.core.enrichment.record import (
    NameIdentifier,
    Affiliation,
    Source,
    ProcessResource,
    EnrichmentRecord,
    EnrichmentBatch,
)


def test_name_identifier_to_dict():
    """NameIdentifier serializes with camelCase keys."""
    ni = NameIdentifier(
        name_identifier="0000-0001-2345-6789",
        name_identifier_scheme="ORCID",
        scheme_uri="https://orcid.org",
    )
    result = ni.to_dict()
    assert result["nameIdentifier"] == "0000-0001-2345-6789"
    assert result["nameIdentifierScheme"] == "ORCID"
    assert result["schemeUri"] == "https://orcid.org"


def test_name_identifier_omits_none_scheme_uri():
    """NameIdentifier omits schemeUri when None."""
    ni = NameIdentifier(
        name_identifier="0000-0001-2345-6789",
        name_identifier_scheme="ORCID",
    )
    result = ni.to_dict()
    assert "schemeUri" not in result


def test_affiliation_to_dict():
    """Affiliation serializes correctly."""
    aff = Affiliation(
        name="Example University",
        affiliation_identifier="https://ror.org/123",
        affiliation_identifier_scheme="ROR",
    )
    result = aff.to_dict()
    assert result["name"] == "Example University"
    assert result["affiliationIdentifier"] == "https://ror.org/123"


def test_source_to_dict():
    """Source serializes as contributor structure."""
    source = Source(name="OpenAlex", contributor_type="Producer")
    result = source.to_dict()
    assert result["name"] == "OpenAlex"
    assert result["contributorType"] == "Producer"


def test_process_resource_to_dict():
    """ProcessResource serializes as relatedIdentifier structure."""
    pr = ProcessResource(
        related_identifier="10.1234/test",
        related_identifier_type="DOI",
        relation_type="IsDescribedBy",
    )
    result = pr.to_dict()
    assert result["relatedIdentifier"] == "10.1234/test"
    assert result["relatedIdentifierType"] == "DOI"
    assert result["relationType"] == "IsDescribedBy"


def test_enrichment_record_to_dict_insert():
    """EnrichmentRecord with insert action serializes correctly."""
    record = EnrichmentRecord(
        doi="10.1234/test",
        contributors=[Source(name="Test", contributor_type="Producer")],
        resources=[ProcessResource(
            related_identifier="10.5678/resource",
            related_identifier_type="DOI",
            relation_type="IsDescribedBy",
        )],
        action="insert",
        field="relatedIdentifiers",
        enriched_value={"relatedIdentifier": "10.5678/other"},
    )
    result = record.to_dict()

    # Check renamed fields
    assert result["doi"] == "10.1234/test"
    assert "contributors" in result
    assert "resources" in result
    assert result["action"] == "insert"
    assert result["field"] == "relatedIdentifiers"
    assert "enrichedValue" in result

    # Ensure old field names are not present
    assert "sources" not in result
    assert "processResources" not in result

    # Ensure timestamps are not present
    assert "created" not in result
    assert "updated" not in result
    assert "produced" not in result


def test_enrichment_record_to_dict_update():
    """EnrichmentRecord with update action includes both originalValue and enrichedValue."""
    record = EnrichmentRecord(
        doi="10.1234/test",
        contributors=[Source(name="Test", contributor_type="Producer")],
        resources=[ProcessResource(
            related_identifier="10.5678/resource",
            related_identifier_type="DOI",
            relation_type="IsDescribedBy",
        )],
        action="update",
        field="publisher",
        original_value="Old Publisher",
        enriched_value="New Publisher",
    )
    result = record.to_dict()

    assert result["action"] == "update"
    assert "originalValue" in result
    assert "enrichedValue" in result


def test_enrichment_record_to_dict_update_child():
    """EnrichmentRecord with updateChild includes originalValue."""
    record = EnrichmentRecord(
        doi="10.1234/test",
        contributors=[Source(name="Test", contributor_type="Producer")],
        resources=[ProcessResource(
            related_identifier="10.5678/resource",
            related_identifier_type="DOI",
            relation_type="IsDescribedBy",
        )],
        action="updateChild",
        field="creators",
        original_value={"name": "John Doe"},
        enriched_value={"name": "John Doe", "affiliation": [{"name": "MIT"}]},
    )
    result = record.to_dict()

    assert result["action"] == "updateChild"
    assert "originalValue" in result
    assert "enrichedValue" in result


def test_enrichment_record_to_dict_delete_child():
    """EnrichmentRecord with deleteChild includes only originalValue."""
    record = EnrichmentRecord(
        doi="10.1234/test",
        contributors=[Source(name="Test", contributor_type="Producer")],
        resources=[ProcessResource(
            related_identifier="10.5678/resource",
            related_identifier_type="DOI",
            relation_type="IsDescribedBy",
        )],
        action="deleteChild",
        field="relatedIdentifiers",
        original_value={"relatedIdentifier": "10.5678/remove"},
    )
    result = record.to_dict()

    assert result["action"] == "deleteChild"
    assert "originalValue" in result
    # deleteChild should not include enrichedValue per schema
    assert "enrichedValue" not in result


def test_enrichment_record_to_json():
    """EnrichmentRecord serializes to valid JSON."""
    record = EnrichmentRecord(
        doi="10.1234/test",
        contributors=[Source(name="Test", contributor_type="Producer")],
        resources=[ProcessResource(
            related_identifier="10.5678/resource",
            related_identifier_type="DOI",
            relation_type="IsDescribedBy",
        )],
        action="insert",
        field="relatedIdentifiers",
        enriched_value={"relatedIdentifier": "10.9999/new"},
    )
    json_str = record.to_json()
    assert '"doi": "10.1234/test"' in json_str
    assert '"contributors"' in json_str
    assert '"resources"' in json_str
    assert '"sources"' not in json_str


def test_enrichment_batch():
    """EnrichmentBatch groups enrichments by DOI."""
    batch = EnrichmentBatch(doi="10.1234/test")
    record = EnrichmentRecord(
        doi="10.1234/test",
        contributors=[Source(name="Test", contributor_type="Producer")],
        resources=[],
        action="insert",
        field="relatedIdentifiers",
    )
    batch.add(record)

    result = batch.to_dict()
    assert result["doi"] == "10.1234/test"
    assert len(result["enrichments"]) == 1
