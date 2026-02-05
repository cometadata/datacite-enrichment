import json
from unittest.mock import patch

from datacite_enrichment.converter import Converter


def test_convert_file_builds_filtered_index(tmp_path):
    """Verify convert_file extracts DOIs and builds filtered index."""
    # Create minimal input file
    input_file = tmp_path / "input.jsonl"
    input_file.write_text('{"doi": "10.1234/test", "value": "enrichment"}\n')

    # Create minimal records file
    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/test", "creators": []}) + "\n" +
        json.dumps({"doi": "10.5678/other", "creators": []}) + "\n"
    )

    # Create minimal config
    config_file = tmp_path / "config.yaml"
    config_file.write_text("""
enrichment:
  sources:
    - name: "Test"
      contributorType: "Producer"
  resources:
    - relatedIdentifier: "10.1234/project"
      relatedIdentifierType: "DOI"
      relationType: "IsDocumentedBy"
      resourceTypeGeneral: "Project"
    - relatedIdentifier: "10.1234/dataset"
      relatedIdentifierType: "DOI"
      relationType: "IsDerivedFrom"
      resourceTypeGeneral: "Dataset"

input:
  format: "jsonl"

doi_derivation:
  type: "direct"
  source_field: "doi"

output:
  field: "relatedIdentifiers"
  action: "insert"

mapping:
  - source_field: "value"
    target:
      relatedIdentifier: "{value}"
      relatedIdentifierType: "DOI"
      relationType: "References"
""")

    converter = Converter(records_file, log_level="WARNING")

    with patch.object(converter.records_index, 'build_index', wraps=converter.records_index.build_index) as mock_build:
        converter.convert_file(input_file, config_file)

        # Verify build_index was called with a doi_filter
        mock_build.assert_called_once()
        call_kwargs = mock_build.call_args[1]
        assert 'doi_filter' in call_kwargs
        assert call_kwargs['doi_filter'] is not None
        assert "10.1234/test" in call_kwargs['doi_filter']


def test_convert_file_only_indexes_needed_dois(tmp_path):
    """Verify only DOIs from input file are indexed."""
    # Input has 1 DOI
    input_file = tmp_path / "input.jsonl"
    input_file.write_text('{"doi": "10.1234/test", "value": "x"}\n')

    # Records file has 2 DOIs
    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/test", "creators": []}) + "\n" +
        json.dumps({"doi": "10.5678/other", "creators": []}) + "\n"
    )

    config_file = tmp_path / "config.yaml"
    config_file.write_text("""
enrichment:
  sources:
    - name: "Test"
      contributorType: "Producer"
  resources:
    - relatedIdentifier: "10.1234/project"
      relatedIdentifierType: "DOI"
      relationType: "IsDocumentedBy"
      resourceTypeGeneral: "Project"
    - relatedIdentifier: "10.1234/dataset"
      relatedIdentifierType: "DOI"
      relationType: "IsDerivedFrom"
      resourceTypeGeneral: "Dataset"

input:
  format: "jsonl"

doi_derivation:
  type: "direct"
  source_field: "doi"

output:
  field: "relatedIdentifiers"
  action: "insert"

mapping:
  - source_field: "value"
    target:
      relatedIdentifier: "{value}"
      relatedIdentifierType: "DOI"
      relationType: "References"
""")

    converter = Converter(records_file, log_level="WARNING")
    converter.convert_file(input_file, config_file)

    # Only the DOI from input should be indexed
    assert converter.records_index.doi_count == 1
    assert converter.records_index.has_doi("10.1234/test")
    assert not converter.records_index.has_doi("10.5678/other")
