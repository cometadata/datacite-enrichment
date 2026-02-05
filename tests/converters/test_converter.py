"""Tests for the Converter class with pre-built index."""

import json

from datacite_enrichment.converter import Converter
from datacite_enrichment.core.records.sqlite_index import RecordsSQLiteIndex


def test_convert_file_uses_prebuilt_index(tmp_path):
    """Verify convert_file uses the pre-built index to look up records."""
    # Create minimal input file - using matched_doi which PreprintMatchingTransformer expects
    input_file = tmp_path / "input.jsonl"
    input_file.write_text('{"doi": "10.1234/test", "matched_doi": "10.5678/ref", "confidence": 0.9}\n')

    # Create a pre-built SQLite index
    db_path = tmp_path / "records.db"
    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/test", "creators": []}) + "\n" +
        json.dumps({"doi": "10.5678/other", "creators": []}) + "\n"
    )
    index = RecordsSQLiteIndex.build(records_file, db_path)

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
  target_doi_field: "doi"

doi_derivation:
  type: "direct"
  source_field: "doi"

output:
  field: "relatedIdentifiers"
  action: "insert"

mapping:
  - source_field: "matched_doi"
    target:
      relatedIdentifier: "{value}"
      relatedIdentifierType: "DOI"
      relationType: "IsVersionOf"
    filters:
      - type: "confidence_threshold"
        field: "confidence"
        min_value: 0.85
""")

    converter = Converter(index, log_level="WARNING")
    output_file = tmp_path / "output.jsonl"
    stats = converter.convert_file(input_file, config_file, output_file)

    # Verify conversion happened successfully
    assert stats.enrichments_created == 1

    # Verify output was written
    assert output_file.exists()
    output_content = output_file.read_text()
    assert "10.1234/test" in output_content


def test_convert_file_handles_missing_doi(tmp_path):
    """Verify convert_file handles DOIs not in index gracefully."""
    # Input has a DOI that's not in the index
    input_file = tmp_path / "input.jsonl"
    input_file.write_text('{"doi": "10.9999/missing", "matched_doi": "10.5678/ref", "confidence": 0.9}\n')

    # Create a pre-built SQLite index without the DOI
    db_path = tmp_path / "records.db"
    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/test", "creators": []}) + "\n"
    )
    index = RecordsSQLiteIndex.build(records_file, db_path)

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
  target_doi_field: "doi"

doi_derivation:
  type: "direct"
  source_field: "doi"

output:
  field: "relatedIdentifiers"
  action: "insert"

mapping:
  - source_field: "matched_doi"
    target:
      relatedIdentifier: "{value}"
      relatedIdentifierType: "DOI"
      relationType: "IsVersionOf"
    filters:
      - type: "confidence_threshold"
        field: "confidence"
        min_value: 0.85
""")

    converter = Converter(index, log_level="WARNING")
    output_file = tmp_path / "output.jsonl"
    stats = converter.convert_file(input_file, config_file, output_file)

    # DOI not in index should be skipped (skipped_no_record)
    assert stats.enrichments_created == 0
    assert stats.skipped_no_record == 1


def test_convert_batch_uses_prebuilt_index(tmp_path):
    """Batch mode should use the pre-built index for all files."""
    # Create two input files with different DOIs
    input1 = tmp_path / "input1.jsonl"
    input1.write_text('{"doi": "10.1234/first", "matched_doi": "10.1111/ref1", "confidence": 0.9}\n')

    input2 = tmp_path / "input2.jsonl"
    input2.write_text('{"doi": "10.5678/second", "matched_doi": "10.2222/ref2", "confidence": 0.9}\n')

    # Create a pre-built SQLite index with all DOIs
    db_path = tmp_path / "records.db"
    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/first", "creators": []}) + "\n" +
        json.dumps({"doi": "10.5678/second", "creators": []}) + "\n"
    )
    index = RecordsSQLiteIndex.build(records_file, db_path)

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
  target_doi_field: "doi"

doi_derivation:
  type: "direct"
  source_field: "doi"

output:
  field: "relatedIdentifiers"
  action: "insert"

mapping:
  - source_field: "matched_doi"
    target:
      relatedIdentifier: "{value}"
      relatedIdentifierType: "DOI"
      relationType: "IsVersionOf"
    filters:
      - type: "confidence_threshold"
        field: "confidence"
        min_value: 0.85
"""

    config1 = tmp_path / "config1.yaml"
    config1.write_text(config_content)
    config2 = tmp_path / "config2.yaml"
    config2.write_text(config_content)

    output_dir = tmp_path / "output"
    output_dir.mkdir()

    converter = Converter(index, log_level="WARNING")
    all_stats = converter.convert_batch(
        [(input1, config1), (input2, config2)],
        output_dir,
    )

    # Both files should have produced enrichments
    assert len(all_stats) == 2
    total_enrichments = sum(s.enrichments_created for s in all_stats.values())
    assert total_enrichments == 2


def test_convert_batch_combined_output(tmp_path):
    """Batch mode with combined=True should write all enrichments to single file."""
    input1 = tmp_path / "input1.jsonl"
    input1.write_text('{"doi": "10.1234/first", "matched_doi": "10.1111/ref1", "confidence": 0.9}\n')

    input2 = tmp_path / "input2.jsonl"
    input2.write_text('{"doi": "10.5678/second", "matched_doi": "10.2222/ref2", "confidence": 0.9}\n')

    # Create a pre-built SQLite index
    db_path = tmp_path / "records.db"
    records_file = tmp_path / "records.jsonl"
    records_file.write_text(
        json.dumps({"doi": "10.1234/first", "creators": []}) + "\n" +
        json.dumps({"doi": "10.5678/second", "creators": []}) + "\n"
    )
    index = RecordsSQLiteIndex.build(records_file, db_path)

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
  target_doi_field: "doi"

doi_derivation:
  type: "direct"
  source_field: "doi"

output:
  field: "relatedIdentifiers"
  action: "insert"

mapping:
  - source_field: "matched_doi"
    target:
      relatedIdentifier: "{value}"
      relatedIdentifierType: "DOI"
      relationType: "IsVersionOf"
    filters:
      - type: "confidence_threshold"
        field: "confidence"
        min_value: 0.85
"""

    config1 = tmp_path / "config1.yaml"
    config1.write_text(config_content)
    config2 = tmp_path / "config2.yaml"
    config2.write_text(config_content)

    output_dir = tmp_path / "output"
    output_dir.mkdir()

    converter = Converter(index, log_level="WARNING")
    converter.convert_batch(
        [(input1, config1), (input2, config2)],
        output_dir,
        combined=True,
    )

    # Combined output file should exist
    combined_file = output_dir / "enrichments.jsonl"
    assert combined_file.exists()

    # Should have 2 lines (one per enrichment)
    lines = combined_file.read_text().strip().split("\n")
    assert len(lines) == 2
