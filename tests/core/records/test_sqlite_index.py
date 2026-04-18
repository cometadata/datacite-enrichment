import gzip
import json
import tempfile
from pathlib import Path

from datacite_enrichment.core.records.sqlite_index import RecordsSQLiteIndex


def test_sqlite_index_get_record():
    """RecordsSQLiteIndex.get_record returns MinimalRecord for existing DOI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"

        # Create index with one record
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record("10.1234/test", [{"name": "John Doe"}], [])
        index._conn.commit()

        record = index.get_record("10.1234/test")
        assert record is not None
        assert record.doi == "10.1234/test"
        assert record.creators == [{"name": "John Doe"}]


def test_sqlite_index_get_record_missing():
    """RecordsSQLiteIndex.get_record returns None for missing DOI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()

        record = index.get_record("10.9999/missing")
        assert record is None


def test_sqlite_index_has_doi():
    """RecordsSQLiteIndex.has_doi returns True for existing DOI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record("10.1234/test", [], [])
        index._conn.commit()

        assert index.has_doi("10.1234/test") is True
        assert index.has_doi("10.9999/missing") is False


def test_sqlite_index_get_creators():
    """get_creators returns creator list for DOI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record("10.1234/test", [{"name": "John"}], [])
        index._conn.commit()

        creators = index.get_creators("10.1234/test")
        assert creators == [{"name": "John"}]

        # Missing DOI returns empty list
        assert index.get_creators("10.9999/missing") == []


def test_sqlite_index_get_related_identifiers():
    """get_related_identifiers returns related IDs for DOI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test",
            [],
            [{"relatedIdentifier": "10.5678/rel", "relationType": "References"}]
        )
        index._conn.commit()

        related = index.get_related_identifiers("10.1234/test")
        assert len(related) == 1
        assert related[0]["relatedIdentifier"] == "10.5678/rel"


def test_sqlite_index_has_related_identifier():
    """has_related_identifier checks for specific related ID."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test",
            [],
            [{"relatedIdentifier": "10.5678/rel", "relationType": "References"}]
        )
        index._conn.commit()

        assert index.has_related_identifier("10.1234/test", "10.5678/rel") is True
        assert index.has_related_identifier("10.1234/test", "10.5678/rel", "References") is True
        assert index.has_related_identifier("10.1234/test", "10.5678/rel", "Cites") is False
        assert index.has_related_identifier("10.1234/test", "10.9999/other") is False


def test_sqlite_index_doi_count():
    """doi_count returns number of indexed DOIs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record("10.1234/a", [], [])
        index._insert_record("10.1234/b", [], [])
        index._conn.commit()

        assert index.doi_count == 2


def test_sqlite_index_is_built_no_table():
    """is_built returns False when table doesn't exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        # Don't create tables - just have empty database

        assert index.is_built is False


def test_sqlite_index_is_built_empty_table():
    """is_built returns False when table exists but is empty."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        # Table exists but no records

        assert index.is_built is False


def test_sqlite_index_is_built_with_data():
    """is_built returns True when table has data."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record("10.1234/test", [], [])
        index._conn.commit()

        assert index.is_built is True


def test_sqlite_index_has_relation_type_match():
    """has_relation_type returns True when record has matching relation type."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test",
            [],
            [{"relatedIdentifier": "10.5678/rel", "relationType": "IsVersionOf", "relatedIdentifierType": "DOI"}]
        )
        index._conn.commit()

        assert index.has_relation_type("10.1234/test", "IsVersionOf") is True


def test_sqlite_index_has_relation_type_with_identifier_type():
    """has_relation_type returns True when relation type AND identifier type match."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test",
            [],
            [{"relatedIdentifier": "10.5678/rel", "relationType": "IsVersionOf", "relatedIdentifierType": "DOI"}]
        )
        index._conn.commit()

        assert index.has_relation_type("10.1234/test", "IsVersionOf", "DOI") is True


def test_sqlite_index_has_relation_type_wrong_identifier_type():
    """has_relation_type returns False when relation type matches but identifier type doesn't."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test",
            [],
            [{"relatedIdentifier": "10.5678/rel", "relationType": "IsVersionOf", "relatedIdentifierType": "DOI"}]
        )
        index._conn.commit()

        assert index.has_relation_type("10.1234/test", "IsVersionOf", "URL") is False


def test_sqlite_index_has_relation_type_no_match():
    """has_relation_type returns False when relation type doesn't exist."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test",
            [],
            [{"relatedIdentifier": "10.5678/rel", "relationType": "IsVersionOf", "relatedIdentifierType": "DOI"}]
        )
        index._conn.commit()

        assert index.has_relation_type("10.1234/test", "Cites") is False


def test_sqlite_index_build_from_jsonl():
    """build_from_file indexes records from JSONL file."""
    import json
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create test JSONL file
        jsonl_path = Path(tmpdir) / "records.jsonl"
        with open(jsonl_path, "w") as f:
            f.write(json.dumps({"doi": "10.1234/a", "creators": [{"name": "Alice"}]}) + "\n")
            f.write(json.dumps({"doi": "10.5678/b", "creators": [{"name": "Bob"}]}) + "\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build_from_file(jsonl_path, db_path)

        assert index.doi_count == 2
        assert index.has_doi("10.1234/a")
        assert index.get_creators("10.1234/a") == [{"name": "Alice"}]


def test_sqlite_index_build_from_jsonapi_format():
    """build_from_file handles JSON:API format (id + attributes)."""
    import json
    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_path = Path(tmpdir) / "records.jsonl"
        with open(jsonl_path, "w") as f:
            f.write(json.dumps({
                "id": "10.1234/test",
                "type": "dois",
                "attributes": {
                    "doi": "10.1234/test",
                    "creators": [{"name": "John"}],
                    "relatedIdentifiers": [{"relatedIdentifier": "10.5678/rel"}]
                }
            }) + "\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build_from_file(jsonl_path, db_path)

        assert index.doi_count == 1
        record = index.get_record("10.1234/test")
        assert record.creators == [{"name": "John"}]
        assert record.related_identifiers == [{"relatedIdentifier": "10.5678/rel"}]


def test_sqlite_index_build_from_directory():
    """build_from_directory recursively indexes all JSONL files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base = Path(tmpdir) / "records"

        # Create nested directory structure
        subdir1 = base / "updated_2024-01"
        subdir2 = base / "updated_2024-02"
        subdir1.mkdir(parents=True)
        subdir2.mkdir(parents=True)

        # Write records to different files
        with open(subdir1 / "part_0000.jsonl", "w") as f:
            f.write(json.dumps({"doi": "10.1234/a", "creators": []}) + "\n")

        with gzip.open(subdir2 / "part_0000.jsonl.gz", "wt") as f:
            f.write(json.dumps({"doi": "10.5678/b", "creators": []}) + "\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build_from_directory(base, db_path)

        assert index.doi_count == 2
        assert index.has_doi("10.1234/a")
        assert index.has_doi("10.5678/b")


def test_sqlite_index_build_from_directory_skips_corrupted():
    """build_from_directory logs warning and continues on corrupted files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        base = Path(tmpdir) / "records"
        base.mkdir()

        # Write valid file
        with open(base / "good.jsonl", "w") as f:
            f.write(json.dumps({"doi": "10.1234/good"}) + "\n")

        # Write corrupted file
        with open(base / "bad.jsonl", "w") as f:
            f.write("not valid json\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build_from_directory(base, db_path)

        # Should still index the good record
        assert index.doi_count == 1
        assert index.has_doi("10.1234/good")


def test_sqlite_index_build_auto_detects_file():
    """build() auto-detects single file input."""
    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_path = Path(tmpdir) / "records.jsonl"
        with open(jsonl_path, "w") as f:
            f.write(json.dumps({"doi": "10.1234/test"}) + "\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build(jsonl_path, db_path)

        assert index.doi_count == 1


def test_sqlite_index_build_auto_detects_directory():
    """build() auto-detects directory input."""
    with tempfile.TemporaryDirectory() as tmpdir:
        records_dir = Path(tmpdir) / "records"
        records_dir.mkdir()

        with open(records_dir / "part.jsonl", "w") as f:
            f.write(json.dumps({"doi": "10.1234/test"}) + "\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build(records_dir, db_path)

        assert index.doi_count == 1


def test_sqlite_index_build_raises_file_not_found():
    """build() raises FileNotFoundError for missing input path."""
    import pytest
    with tempfile.TemporaryDirectory() as tmpdir:
        missing_path = Path(tmpdir) / "nonexistent.jsonl"
        db_path = Path(tmpdir) / "test.db"

        with pytest.raises(FileNotFoundError, match="Input path not found"):
            RecordsSQLiteIndex.build(missing_path, db_path)


def test_sqlite_index_build_raises_file_exists():
    """build() raises FileExistsError when database exists and force=False."""
    import pytest
    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_path = Path(tmpdir) / "records.jsonl"
        with open(jsonl_path, "w") as f:
            f.write(json.dumps({"doi": "10.1234/test"}) + "\n")

        db_path = Path(tmpdir) / "test.db"
        # Create existing database
        db_path.touch()

        with pytest.raises(FileExistsError, match="Database already exists"):
            RecordsSQLiteIndex.build(jsonl_path, db_path)


def test_sqlite_index_build_force_overwrites():
    """build() with force=True overwrites existing database."""
    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_path = Path(tmpdir) / "records.jsonl"
        with open(jsonl_path, "w") as f:
            f.write(json.dumps({"doi": "10.1234/test"}) + "\n")

        db_path = Path(tmpdir) / "test.db"
        # Create existing database
        db_path.touch()

        # Should succeed with force=True
        index = RecordsSQLiteIndex.build(jsonl_path, db_path, force=True)
        assert index.doi_count == 1


def test_sqlite_index_get_field():
    """get_field returns specific field from stored attributes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test",
            [{"name": "John"}],
            [],
            attributes={
                "creators": [{"name": "John"}],
                "types": {
                    "resourceType": "Journal article",
                    "resourceTypeGeneral": "Text",
                    "bibtex": "article",
                    "citeproc": "article-journal",
                },
            },
        )
        index._conn.commit()

        types = index.get_field("10.1234/test", "types")
        assert types is not None
        assert types["resourceTypeGeneral"] == "Text"
        assert types["bibtex"] == "article"
        assert types["citeproc"] == "article-journal"

        creators = index.get_field("10.1234/test", "creators")
        assert creators == [{"name": "John"}]


def test_sqlite_index_get_field_missing_doi():
    """get_field returns None for missing DOI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()

        assert index.get_field("10.9999/missing", "types") is None


def test_sqlite_index_get_field_missing_field():
    """get_field returns None for field not in attributes."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record(
            "10.1234/test", [], [],
            attributes={"creators": []},
        )
        index._conn.commit()

        assert index.get_field("10.1234/test", "types") is None


def test_sqlite_index_get_field_no_attributes():
    """get_field returns None when record has no attributes stored."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex(db_path)
        index._create_tables()
        index._insert_record("10.1234/test", [], [])
        index._conn.commit()

        assert index.get_field("10.1234/test", "types") is None


def test_sqlite_index_build_stores_attributes():
    """build_from_file stores full attributes accessible via get_field."""
    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_path = Path(tmpdir) / "records.jsonl"
        with open(jsonl_path, "w") as f:
            f.write(json.dumps({
                "doi": "10.1234/test",
                "creators": [{"name": "Alice"}],
                "types": {
                    "resourceType": "Dataset",
                    "resourceTypeGeneral": "Dataset",
                    "bibtex": "misc",
                },
                "relatedIdentifiers": [],
            }) + "\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build_from_file(jsonl_path, db_path)

        types = index.get_field("10.1234/test", "types")
        assert types is not None
        assert types["resourceTypeGeneral"] == "Dataset"
        assert types["bibtex"] == "misc"

        # Existing accessors still work
        assert index.get_creators("10.1234/test") == [{"name": "Alice"}]


def test_sqlite_index_build_jsonapi_stores_attributes():
    """build_from_file stores attributes from JSON:API format records."""
    with tempfile.TemporaryDirectory() as tmpdir:
        jsonl_path = Path(tmpdir) / "records.jsonl"
        with open(jsonl_path, "w") as f:
            f.write(json.dumps({
                "id": "10.1234/test",
                "type": "dois",
                "attributes": {
                    "doi": "10.1234/test",
                    "creators": [{"name": "Bob", "nameType": "Personal"}],
                    "types": {
                        "resourceType": "Preprint",
                        "resourceTypeGeneral": "Preprint",
                    },
                    "relatedIdentifiers": [],
                },
            }) + "\n")

        db_path = Path(tmpdir) / "test.db"
        index = RecordsSQLiteIndex.build_from_file(jsonl_path, db_path)

        types = index.get_field("10.1234/test", "types")
        assert types is not None
        assert types["resourceType"] == "Preprint"

        # Existing accessors unaffected
        creators = index.get_creators("10.1234/test")
        assert creators[0]["nameType"] == "Personal"
