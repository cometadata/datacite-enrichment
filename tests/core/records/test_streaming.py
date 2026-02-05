import json
import tempfile
from pathlib import Path

from datacite_enrichment.config.models import (
    DOIDerivation,
    EnrichmentConfig,
    InputConfig,
    MappingConfig,
    OutputConfig,
    ResourceConfig,
    SourceConfig,
    TransformerConfig,
)
from datacite_enrichment.core.records.streaming import (
    _extract_doi_from_record,
    count_jsonl,
    extract_dois_from_input,
    stream_json_array,
    stream_jsonl,
)


def test_stream_jsonl():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"id": 1}\n')
        f.write('{"id": 2}\n')
        path = Path(f.name)

    try:
        records = list(stream_jsonl(path))
        assert len(records) == 2
        assert records[0]["id"] == 1
        assert records[1]["id"] == 2
    finally:
        path.unlink()


def test_stream_jsonl_skips_empty_lines():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"id": 1}\n')
        f.write('\n')
        f.write('{"id": 2}\n')
        path = Path(f.name)

    try:
        records = list(stream_jsonl(path))
        assert len(records) == 2
    finally:
        path.unlink()


def test_count_jsonl():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"id": 1}\n')
        f.write('{"id": 2}\n')
        f.write('{"id": 3}\n')
        path = Path(f.name)

    try:
        assert count_jsonl(path) == 3
    finally:
        path.unlink()


def test_stream_json_array():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump([{"id": 1}, {"id": 2}], f)
        path = Path(f.name)

    try:
        records = list(stream_json_array(path))
        assert len(records) == 2
    finally:
        path.unlink()


def test_extract_doi_direct_field():
    """Extract DOI using direct field access."""
    record = {"datacite_doi": "10.1234/test"}
    doi_config = DOIDerivation(type="direct", source_field="datacite_doi")
    result = _extract_doi_from_record(record, doi_config)
    assert result == "10.1234/test"


def test_extract_doi_nested_field():
    """Extract DOI from nested field path."""
    record = {"metadata": {"doi": "10.1234/nested"}}
    doi_config = DOIDerivation(type="direct", source_field="metadata.doi")
    result = _extract_doi_from_record(record, doi_config)
    assert result == "10.1234/nested"


def test_extract_doi_transform():
    """Extract DOI using regex transform."""
    record = {"arxiv_id": "arXiv:2301.00001"}
    doi_config = DOIDerivation(
        type="transform",
        source_field="arxiv_id",
        pattern=r"arXiv:(.*)",
        template="10.48550/arxiv.{0}",
    )
    result = _extract_doi_from_record(record, doi_config)
    assert result == "10.48550/arxiv.2301.00001"


def test_extract_doi_missing_field_returns_none():
    """Return None when field is missing."""
    record = {"other_field": "value"}
    doi_config = DOIDerivation(type="direct", source_field="missing")
    result = _extract_doi_from_record(record, doi_config)
    assert result is None


def test_extract_doi_transform_no_match_returns_none():
    """Return None when transform pattern doesn't match."""
    record = {"arxiv_id": "invalid-format"}
    doi_config = DOIDerivation(
        type="transform",
        source_field="arxiv_id",
        pattern=r"arXiv:(.*)",
        template="10.48550/arxiv.{0}",
    )
    result = _extract_doi_from_record(record, doi_config)
    assert result is None


def test_extract_doi_transform_nested_field():
    """Extract DOI using transform from nested field path."""
    record = {"metadata": {"arxiv_id": "arXiv:2301.00001"}}
    doi_config = DOIDerivation(
        type="transform",
        source_field="metadata.arxiv_id",
        pattern=r"arXiv:(.*)",
        template="10.48550/arxiv.{0}",
    )
    result = _extract_doi_from_record(record, doi_config)
    assert result == "10.48550/arxiv.2301.00001"


# Tests for extract_dois_from_input


def _make_minimal_config(
    input_format: str = "jsonl",
    doi_type: str = "direct",
    source_field: str = "doi",
    pattern: str = None,
    template: str = None,
) -> TransformerConfig:
    """Create minimal config for testing DOI extraction."""
    return TransformerConfig(
        enrichment=EnrichmentConfig(
            sources=[SourceConfig(name="Test", contributor_type="Producer")],
            resources=[
                ResourceConfig(
                    related_identifier="10.1234/test",
                    related_identifier_type="DOI",
                    relation_type="IsDocumentedBy",
                    resource_type_general="Project",
                ),
                ResourceConfig(
                    related_identifier="10.1234/dataset",
                    related_identifier_type="DOI",
                    relation_type="IsDerivedFrom",
                    resource_type_general="Dataset",
                ),
            ],
        ),
        input=InputConfig(format=input_format),
        doi_derivation=DOIDerivation(
            type=doi_type,
            source_field=source_field,
            pattern=pattern,
            template=template,
        ),
        output=OutputConfig(field="relatedIdentifiers", action="insert"),
        mapping=[MappingConfig(source_field="value")],
    )


def test_extract_dois_from_jsonl():
    """Extract DOIs from JSONL file with direct field."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"doi": "10.1234/first"}\n')
        f.write('{"doi": "10.5678/second"}\n')
        f.write('{"doi": "10.1234/first"}\n')  # duplicate
        path = Path(f.name)

    try:
        config = _make_minimal_config(input_format="jsonl", source_field="doi")
        dois = extract_dois_from_input(path, config)
        assert len(dois) == 2
        assert "10.1234/first" in dois
        assert "10.5678/second" in dois
    finally:
        path.unlink()


def test_extract_dois_from_json_array():
    """Extract DOIs from JSON array file."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump([
            {"doi": "10.1234/first"},
            {"doi": "10.5678/second"},
        ], f)
        path = Path(f.name)

    try:
        config = _make_minimal_config(input_format="json_array", source_field="doi")
        dois = extract_dois_from_input(path, config)
        assert len(dois) == 2
    finally:
        path.unlink()


def test_extract_dois_with_transform():
    """Extract DOIs using regex transform."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"arxiv_id": "arXiv:2301.00001"}\n')
        f.write('{"arxiv_id": "arXiv:2301.00002"}\n')
        path = Path(f.name)

    try:
        config = _make_minimal_config(
            input_format="jsonl",
            doi_type="transform",
            source_field="arxiv_id",
            pattern=r"arXiv:(.*)",
            template="10.48550/arxiv.{0}",
        )
        dois = extract_dois_from_input(path, config)
        assert len(dois) == 2
        assert "10.48550/arxiv.2301.00001" in dois
        assert "10.48550/arxiv.2301.00002" in dois
    finally:
        path.unlink()


def test_extract_dois_normalizes():
    """DOIs should be normalized (lowercase)."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"doi": "10.1234/TEST"}\n')
        f.write('{"doi": "10.1234/test"}\n')  # same DOI, different case
        path = Path(f.name)

    try:
        config = _make_minimal_config(source_field="doi")
        dois = extract_dois_from_input(path, config)
        assert len(dois) == 1
        assert "10.1234/test" in dois
    finally:
        path.unlink()


def test_extract_dois_skips_invalid():
    """Records without valid DOIs are skipped."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"doi": "10.1234/valid"}\n')
        f.write('{"other": "no doi"}\n')
        f.write('{"doi": null}\n')
        path = Path(f.name)

    try:
        config = _make_minimal_config(source_field="doi")
        dois = extract_dois_from_input(path, config)
        assert len(dois) == 1
        assert "10.1234/valid" in dois
    finally:
        path.unlink()
