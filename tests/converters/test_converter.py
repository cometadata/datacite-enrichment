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


def test_convert_batch_collects_all_dois_first(tmp_path):
    """Batch mode should collect DOIs from all files before building index."""
    # Create two input files with different DOIs
    input1 = tmp_path / "input1.jsonl"
    input1.write_text('{"doi": "10.1234/first", "value": "x"}\n')

    input2 = tmp_path / "input2.jsonl"
    input2.write_text('{"doi": "10.5678/second", "value": "y"}\n')

    # Records file has both DOIs plus one extra
    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/first", "creators": []}) + "\n" +
        json.dumps({"doi": "10.5678/second", "creators": []}) + "\n" +
        json.dumps({"doi": "10.9999/unused", "creators": []}) + "\n"
    )

    config_content = """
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
"""

    config1 = tmp_path / "config1.yaml"
    config1.write_text(config_content)
    config2 = tmp_path / "config2.yaml"
    config2.write_text(config_content)

    output_dir = tmp_path / "output"
    output_dir.mkdir()

    converter = Converter(records_file, log_level="WARNING")

    with patch.object(converter.records_index, 'build_index', wraps=converter.records_index.build_index) as mock_build:
        converter.convert_batch(
            [(input1, config1), (input2, config2)],
            output_dir,
        )

        # build_index should be called exactly once
        assert mock_build.call_count == 1

        # The filter should contain DOIs from both files
        call_kwargs = mock_build.call_args[1]
        doi_filter = call_kwargs['doi_filter']
        assert "10.1234/first" in doi_filter
        assert "10.5678/second" in doi_filter
        assert len(doi_filter) == 2


def test_convert_batch_indexes_union_of_dois(tmp_path):
    """Batch mode index should contain only DOIs from input files."""
    input1 = tmp_path / "input1.jsonl"
    input1.write_text('{"doi": "10.1234/first", "value": "x"}\n')

    input2 = tmp_path / "input2.jsonl"
    input2.write_text('{"doi": "10.5678/second", "value": "y"}\n')

    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/first", "creators": []}) + "\n" +
        json.dumps({"doi": "10.5678/second", "creators": []}) + "\n" +
        json.dumps({"doi": "10.9999/unused", "creators": []}) + "\n"
    )

    config_content = """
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
"""

    config1 = tmp_path / "config1.yaml"
    config1.write_text(config_content)
    config2 = tmp_path / "config2.yaml"
    config2.write_text(config_content)

    output_dir = tmp_path / "output"
    output_dir.mkdir()

    converter = Converter(records_file, log_level="WARNING")
    converter.convert_batch([(input1, config1), (input2, config2)], output_dir)

    # Index should have exactly 2 DOIs (from both inputs), not 3
    assert converter.records_index.doi_count == 2
    assert converter.records_index.has_doi("10.1234/first")
    assert converter.records_index.has_doi("10.5678/second")
    assert not converter.records_index.has_doi("10.9999/unused")
