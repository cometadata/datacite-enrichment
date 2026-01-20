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
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write(json.dumps({
            "doi": "10.1234/test",
            "action": "insert_child",
            "field": "relatedIdentifiers",
            "sources": [{"name": "Test"}],
            "processResources": [],
            "created": "2024-01-01T00:00:00Z",
            "updated": "2024-01-01T00:00:00Z",
            "produced": "2024-01-01T00:00:00Z",
        }) + "\n")
        path = Path(f.name)

    try:
        index = EnrichmentIndex()
        count = index.add_enrichment_file(path)
        assert count == 1
        assert index.has_doi("10.1234/test")
        enrichments = index.get_enrichments("10.1234/test")
        assert len(enrichments) == 1
        assert enrichments[0].action == "insert_child"
    finally:
        path.unlink()
