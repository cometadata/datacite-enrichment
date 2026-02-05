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
