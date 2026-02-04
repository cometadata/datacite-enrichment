import json
import tempfile
from pathlib import Path

from datacite_enrichment.core.records.indexing import (
    RecordsIndex,
    MinimalRecord,
    EnrichmentIndex,
    ParsedEnrichment,
)


def test_minimal_record_from_record():
    record = {"doi": "10.1234/test", "creators": [{"name": "John"}]}
    minimal = MinimalRecord.from_record(record)
    assert minimal.doi == "10.1234/test"
    assert minimal.creators == [{"name": "John"}]


def test_minimal_record_from_jsonapi_format():
    record = {"attributes": {"doi": "10.1234/test", "creators": [{"name": "John"}]}}
    minimal = MinimalRecord.from_record(record)
    assert minimal.doi == "10.1234/test"


def test_records_index_build_and_lookup():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write(json.dumps({"doi": "10.1234/test", "creators": [{"name": "John"}]}) + "\n")
        f.write(json.dumps({"doi": "10.5678/other", "creators": []}) + "\n")
        path = Path(f.name)

    try:
        index = RecordsIndex()
        count = index.build_index(path)
        assert count == 2
        assert index.has_doi("10.1234/test")
        assert index.has_doi("10.5678/other")
        assert not index.has_doi("10.9999/missing")
        assert index.get_creators("10.1234/test") == [{"name": "John"}]
    finally:
        path.unlink()


def test_enrichment_index_add_and_get():
    """EnrichmentIndex loads enrichments with new schema format."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write(json.dumps({
            "doi": "10.1234/test",
            "action": "insert",
            "field": "relatedIdentifiers",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "enrichedValue": {"relatedIdentifier": "10.9999/new"},
        }) + "\n")
        path = Path(f.name)

    try:
        index = EnrichmentIndex()
        count = index.add_enrichment_file(path)
        assert count == 1
        assert index.has_doi("10.1234/test")
        enrichments = index.get_enrichments("10.1234/test")
        assert len(enrichments) == 1
        assert enrichments[0].action == "insert"
        assert enrichments[0].contributors == [{"name": "Test", "contributorType": "Producer"}]
        assert enrichments[0].resources[0]["relatedIdentifier"] == "10.5678/resource"
    finally:
        path.unlink()


def test_parsed_enrichment_from_dict():
    """ParsedEnrichment parses new schema format."""
    data = {
        "contributors": [{"name": "Test", "contributorType": "Producer"}],
        "resources": [{
            "relatedIdentifier": "10.5678/resource",
            "relatedIdentifierType": "DOI",
            "relationType": "IsDescribedBy",
        }],
        "action": "updateChild",
        "field": "creators",
        "originalValue": {"name": "John"},
        "enrichedValue": {"name": "John", "affiliation": [{"name": "MIT"}]},
    }
    parsed = ParsedEnrichment.from_dict(data)
    assert parsed.action == "updateChild"
    assert parsed.contributors == [{"name": "Test", "contributorType": "Producer"}]
    assert parsed.resources[0]["relatedIdentifier"] == "10.5678/resource"
    assert parsed.original_value == {"name": "John"}
    assert parsed.enriched_value["affiliation"] == [{"name": "MIT"}]


def test_parsed_enrichment_to_dict():
    """ParsedEnrichment serializes back to new schema format."""
    parsed = ParsedEnrichment(
        contributors=[{"name": "Test", "contributorType": "Producer"}],
        resources=[{
            "relatedIdentifier": "10.5678/resource",
            "relatedIdentifierType": "DOI",
            "relationType": "IsDescribedBy",
        }],
        action="insert",
        field="relatedIdentifiers",
        original_value=None,
        enriched_value={"relatedIdentifier": "10.9999/new"},
    )
    result = parsed.to_dict()
    assert "contributors" in result
    assert "resources" in result
    assert "sources" not in result
    assert "processResources" not in result
    assert "created" not in result
