import json
import tempfile
from pathlib import Path

from datacite_enrichment.config.models import DOIDerivation
from datacite_enrichment.core.records.streaming import (
    stream_jsonl,
    stream_json_array,
    count_jsonl,
    _extract_doi_from_record,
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
