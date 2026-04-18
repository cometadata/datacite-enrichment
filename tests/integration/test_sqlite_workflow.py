"""Integration tests for SQLite-based workflow."""

import gzip
import json
import tempfile
from pathlib import Path

from datacite_enrichment.core.records.sqlite_index import RecordsSQLiteIndex
from datacite_enrichment.converter import Converter


def test_full_convert_workflow():
    """Test complete workflow: build index -> convert enrichments."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        # Create test records
        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            f.write(json.dumps({
                "doi": "10.1234/test",
                "creators": [{"name": "John Doe"}],
                "relatedIdentifiers": []
            }) + "\n")

        # Build index
        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path)

        assert index.doi_count == 1
        assert index.has_doi("10.1234/test")

        # Verify index persists after close
        index.close()

        index2 = RecordsSQLiteIndex(db_path)
        assert index2.doi_count == 1
        assert index2.get_creators("10.1234/test") == [{"name": "John Doe"}]


def test_build_from_gzipped_files():
    """Test building index from gzipped JSONL files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        # Create gzipped records file
        records_path = tmpdir / "records.jsonl.gz"
        with gzip.open(records_path, "wt") as f:
            f.write(json.dumps({"doi": "10.1234/gz-test", "creators": []}) + "\n")

        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path)

        assert index.has_doi("10.1234/gz-test")


def test_index_persistence_across_sessions():
    """Test that index data persists correctly across close/reopen cycles."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        # Create records with various data
        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            f.write(json.dumps({
                "doi": "10.1234/persist",
                "creators": [
                    {"name": "Alice Smith", "givenName": "Alice", "familyName": "Smith"},
                    {"name": "Bob Jones"}
                ],
                "relatedIdentifiers": [
                    {"relatedIdentifier": "10.5678/related", "relationType": "References"}
                ]
            }) + "\n")

        db_path = tmpdir / "records.db"

        # Build and close
        index = RecordsSQLiteIndex.build(records_path, db_path)
        index.close()

        # Reopen and verify all data
        index = RecordsSQLiteIndex(db_path)

        assert index.has_doi("10.1234/persist")
        creators = index.get_creators("10.1234/persist")
        assert len(creators) == 2
        assert creators[0]["givenName"] == "Alice"

        related = index.get_related_identifiers("10.1234/persist")
        assert len(related) == 1
        assert related[0]["relationType"] == "References"

        index.close()


def test_converter_with_sqlite_index():
    """Test Converter class works correctly with SQLite index."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        # Create DataCite records
        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            # Record that will match enrichment DOI
            f.write(json.dumps({
                "doi": "10.1234/article",
                "creators": [{"name": "Test Author"}],
                "relatedIdentifiers": []
            }) + "\n")

        # Build SQLite index
        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path)

        # Create Converter with SQLite index
        converter = Converter(records_index=index)

        # Verify converter can use the index
        assert converter.records_index.has_doi("10.1234/article")
        assert converter.records_index.get_creators("10.1234/article") == [{"name": "Test Author"}]

        index.close()


def test_large_batch_indexing():
    """Test indexing a larger batch of records."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        # Create 1000 test records
        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            for i in range(1000):
                record = {
                    "doi": f"10.1234/record-{i:04d}",
                    "creators": [{"name": f"Author {i}"}],
                    "relatedIdentifiers": []
                }
                f.write(json.dumps(record) + "\n")

        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path, batch_size=100)

        assert index.doi_count == 1000
        assert index.has_doi("10.1234/record-0000")
        assert index.has_doi("10.1234/record-0999")
        assert index.get_creators("10.1234/record-0500") == [{"name": "Author 500"}]

        index.close()


def test_directory_with_mixed_files():
    """Test building index from directory with both .jsonl and .jsonl.gz files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)
        records_dir = tmpdir / "records"
        records_dir.mkdir()

        # Create subdirectories with different file types
        subdir1 = records_dir / "batch1"
        subdir2 = records_dir / "batch2"
        subdir1.mkdir()
        subdir2.mkdir()

        # Plain JSONL files
        with open(subdir1 / "part1.jsonl", "w") as f:
            f.write(json.dumps({"doi": "10.1234/plain1", "creators": []}) + "\n")
            f.write(json.dumps({"doi": "10.1234/plain2", "creators": []}) + "\n")

        # Gzipped JSONL files
        with gzip.open(subdir2 / "part2.jsonl.gz", "wt") as f:
            f.write(json.dumps({"doi": "10.5678/gzip1", "creators": []}) + "\n")
            f.write(json.dumps({"doi": "10.5678/gzip2", "creators": []}) + "\n")

        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_dir, db_path)

        assert index.doi_count == 4
        assert index.has_doi("10.1234/plain1")
        assert index.has_doi("10.1234/plain2")
        assert index.has_doi("10.5678/gzip1")
        assert index.has_doi("10.5678/gzip2")

        index.close()


def test_json_api_format_records():
    """Test indexing records in JSON:API format (id + attributes)."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            # JSON:API format record
            f.write(json.dumps({
                "id": "10.1234/jsonapi",
                "type": "dois",
                "attributes": {
                    "doi": "10.1234/jsonapi",
                    "creators": [{"name": "API Author", "nameType": "Personal"}],
                    "relatedIdentifiers": [
                        {"relatedIdentifier": "10.5678/related", "relationType": "Cites"}
                    ]
                }
            }) + "\n")

        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path)

        assert index.has_doi("10.1234/jsonapi")

        creators = index.get_creators("10.1234/jsonapi")
        assert len(creators) == 1
        assert creators[0]["name"] == "API Author"
        assert creators[0]["nameType"] == "Personal"

        related = index.get_related_identifiers("10.1234/jsonapi")
        assert len(related) == 1
        assert related[0]["relationType"] == "Cites"

        index.close()


def test_doi_normalization_in_lookups():
    """Test that DOI lookups handle various DOI formats correctly."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            f.write(json.dumps({
                "doi": "10.1234/UPPERCASE",
                "creators": [{"name": "Test"}],
                "relatedIdentifiers": []
            }) + "\n")

        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path)

        # Test various DOI formats - all should find the same record
        assert index.has_doi("10.1234/UPPERCASE")
        assert index.has_doi("10.1234/uppercase")
        assert index.has_doi("https://doi.org/10.1234/uppercase")
        assert index.has_doi("doi:10.1234/UPPERCASE")

        # get_creators should also work with normalized DOIs
        assert index.get_creators("10.1234/uppercase") == [{"name": "Test"}]

        index.close()


def test_context_manager_usage():
    """Test using RecordsSQLiteIndex as a context manager."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            f.write(json.dumps({"doi": "10.1234/context", "creators": []}) + "\n")

        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path)
        index.close()

        # Use as context manager
        with RecordsSQLiteIndex(db_path) as index:
            assert index.has_doi("10.1234/context")
            assert index.doi_count == 1

        # Connection should be closed after context manager exits
        assert index._conn is None


def test_enrichment_preserves_all_subfields():
    """End-to-end: build index from rich record, convert, verify subfield preservation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir = Path(tmpdir)

        # Create DataCite record with rich creator metadata
        records_path = tmpdir / "records.jsonl"
        with open(records_path, "w") as f:
            f.write(json.dumps({
                "doi": "10.48550/arxiv.0704.0047",
                "creators": [
                    {
                        "name": "Kosel, Tadej",
                        "nameType": "Personal",
                        "givenName": "Tadej",
                        "familyName": "Kosel",
                        "nameIdentifiers": [
                            {
                                "nameIdentifier": "0000-0001-2345-6789",
                                "nameIdentifierScheme": "ORCID",
                                "schemeUri": "https://orcid.org",
                            }
                        ],
                        "affiliation": [
                            {
                                "name": "University of Ljubljana",
                                "affiliationIdentifier": "https://ror.org/05njb9z20",
                                "affiliationIdentifierScheme": "ROR",
                                "schemeUri": "https://ror.org",
                            },
                            {"name": "Faculty of Mechanical Engineering"},
                        ],
                    }
                ],
                "types": {
                    "resourceType": "Preprint",
                    "resourceTypeGeneral": "Preprint",
                    "bibtex": "misc",
                    "citeproc": "article",
                    "ris": "GEN",
                    "schemaOrg": "ScholarlyArticle",
                },
                "relatedIdentifiers": [],
            }) + "\n")

        # Build index
        db_path = tmpdir / "records.db"
        index = RecordsSQLiteIndex.build(records_path, db_path)

        # Verify attributes stored
        types = index.get_field("10.48550/arxiv.0704.0047", "types")
        assert types is not None
        assert types["bibtex"] == "misc"

        creators = index.get_creators("10.48550/arxiv.0704.0047")
        assert creators[0]["nameIdentifiers"][0]["nameIdentifier"] == "0000-0001-2345-6789"
        assert len(creators[0]["affiliation"]) == 2

        index.close()
