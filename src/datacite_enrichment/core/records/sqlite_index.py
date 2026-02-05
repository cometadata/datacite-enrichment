"""SQLite-backed index for DataCite records."""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .indexing import MinimalRecord
from ..identifiers.doi import normalize_doi

logger = logging.getLogger(__name__)


class RecordsSQLiteIndex:
    """SQLite-backed index for looking up DataCite records by DOI.

    Provides same interface as RecordsIndex but stores data in SQLite
    for scalability with 10M+ records.
    """

    def __init__(self, db_path: Union[str, Path]):
        """Initialize connection to SQLite database.

        Args:
            db_path: Path to SQLite database file.
        """
        self.db_path = Path(db_path)
        self._conn: Optional[sqlite3.Connection] = None
        self._connect()

    def _connect(self) -> None:
        """Establish database connection."""
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")

    def _create_tables(self) -> None:
        """Create database schema."""
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                doi TEXT PRIMARY KEY,
                creators TEXT,
                related_identifiers TEXT
            )
        """)
        self._conn.commit()

    def _insert_record(
        self,
        doi: str,
        creators: List[Dict[str, Any]],
        related_identifiers: List[Dict[str, Any]],
    ) -> None:
        """Insert or replace a record."""
        self._conn.execute(
            "INSERT OR REPLACE INTO records (doi, creators, related_identifiers) VALUES (?, ?, ?)",
            (normalize_doi(doi), json.dumps(creators), json.dumps(related_identifiers))
        )

    def has_doi(self, doi: str) -> bool:
        """Check if DOI exists in the index."""
        cursor = self._conn.execute(
            "SELECT 1 FROM records WHERE doi = ?",
            (normalize_doi(doi),)
        )
        return cursor.fetchone() is not None

    def get_record(self, doi: str) -> Optional[MinimalRecord]:
        """Get minimal record by DOI."""
        cursor = self._conn.execute(
            "SELECT doi, creators, related_identifiers FROM records WHERE doi = ?",
            (normalize_doi(doi),)
        )
        row = cursor.fetchone()
        if row:
            return MinimalRecord(
                doi=row[0],
                creators=json.loads(row[1]) if row[1] else [],
                related_identifiers=json.loads(row[2]) if row[2] else [],
            )
        return None

    def get_creators(self, doi: str) -> List[Dict[str, Any]]:
        """Get creators for a DOI.

        Args:
            doi: DOI to look up.

        Returns:
            List of creator objects, empty if DOI not found.
        """
        record = self.get_record(doi)
        return record.creators if record else []

    def get_related_identifiers(self, doi: str) -> List[Dict[str, Any]]:
        """Get related identifiers for a DOI.

        Args:
            doi: DOI to look up.

        Returns:
            List of related identifier objects, empty if DOI not found.
        """
        record = self.get_record(doi)
        return record.related_identifiers if record else []

    def has_related_identifier(
        self,
        doi: str,
        related_id: str,
        relation_type: Optional[str] = None
    ) -> bool:
        """Check if a related identifier already exists.

        Args:
            doi: DOI of the record to check.
            related_id: Related identifier value to look for.
            relation_type: Optional relation type to match.

        Returns:
            True if the related identifier exists.
        """
        related_ids = self.get_related_identifiers(doi)
        related_id_normalized = normalize_doi(related_id)

        for rel in related_ids:
            rel_id = normalize_doi(rel.get("relatedIdentifier", ""))
            if rel_id == related_id_normalized:
                if relation_type is None:
                    return True
                if rel.get("relationType") == relation_type:
                    return True
        return False

    def has_relation_type(
        self,
        doi: str,
        relation_type: str,
        identifier_type: Optional[str] = None
    ) -> bool:
        """Check if record has ANY related identifier with the given relation type.

        Args:
            doi: DOI of the record to check.
            relation_type: Relation type to look for.
            identifier_type: Optional identifier type to match.

        Returns:
            True if any related identifier matches the criteria.
        """
        related_ids = self.get_related_identifiers(doi)

        for rel in related_ids:
            if rel.get("relationType") == relation_type:
                if identifier_type is None:
                    return True
                if rel.get("relatedIdentifierType") == identifier_type:
                    return True
        return False

    @property
    def doi_count(self) -> int:
        """Number of DOIs in the index."""
        cursor = self._conn.execute("SELECT COUNT(*) FROM records")
        return cursor.fetchone()[0]

    @property
    def is_built(self) -> bool:
        """Whether the index has been built (table exists with data)."""
        try:
            cursor = self._conn.execute("SELECT COUNT(*) FROM records")
            return cursor.fetchone()[0] > 0
        except sqlite3.OperationalError:
            return False

    def close(self) -> None:
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

    @classmethod
    def build(
        cls,
        input_path: Union[str, Path],
        db_path: Union[str, Path],
        batch_size: int = 10000,
        force: bool = False,
    ) -> "RecordsSQLiteIndex":
        """Build SQLite index from file or directory.

        Auto-detects whether input is a single file or directory.

        Args:
            input_path: Path to JSONL file or directory of JSONL files.
            db_path: Path for output SQLite database.
            batch_size: Records per commit batch.
            force: If True, overwrite existing database.

        Returns:
            RecordsSQLiteIndex instance connected to the built database.

        Raises:
            FileExistsError: If database exists and force=False.
            FileNotFoundError: If input path doesn't exist.
        """
        input_path = Path(input_path)
        db_path = Path(db_path)

        if not input_path.exists():
            raise FileNotFoundError(f"Input path not found: {input_path}")

        if db_path.exists() and not force:
            raise FileExistsError(
                f"Database already exists: {db_path}. Use force=True to overwrite."
            )

        if input_path.is_dir():
            return cls.build_from_directory(input_path, db_path, batch_size)
        else:
            return cls.build_from_file(input_path, db_path, batch_size)

    @classmethod
    def build_from_file(
        cls,
        input_path: Union[str, Path],
        db_path: Union[str, Path],
        batch_size: int = 10000,
    ) -> "RecordsSQLiteIndex":
        """Build SQLite index from a JSONL file.

        Args:
            input_path: Path to JSONL file (can be .jsonl or .jsonl.gz).
            db_path: Path for output SQLite database.
            batch_size: Records per commit batch.

        Returns:
            RecordsSQLiteIndex instance connected to the built database.
        """
        from .streaming import stream_jsonl

        input_path = Path(input_path)
        db_path = Path(db_path)

        # Remove existing database
        if db_path.exists():
            db_path.unlink()

        index = cls(db_path)
        index._create_tables()

        count = 0
        batch_count = 0

        logger.info(f"Building index from {input_path}")

        for record in stream_jsonl(input_path):
            doi, creators, related_ids = cls._extract_record_data(record)

            if doi:
                index._insert_record(doi, creators, related_ids)
                count += 1
                batch_count += 1

                if batch_count >= batch_size:
                    index._conn.commit()
                    batch_count = 0
                    logger.info(f"Indexed {count:,} records...")

        index._conn.commit()
        logger.info(f"Index complete: {count:,} records")

        return index

    @classmethod
    def build_from_directory(
        cls,
        input_dir: Union[str, Path],
        db_path: Union[str, Path],
        batch_size: int = 10000,
    ) -> "RecordsSQLiteIndex":
        """Build SQLite index from directory of JSONL files.

        Recursively finds all .jsonl and .jsonl.gz files in the directory
        and indexes them.

        Args:
            input_dir: Directory containing JSONL files.
            db_path: Path for output SQLite database.
            batch_size: Records per commit batch.

        Returns:
            RecordsSQLiteIndex instance connected to the built database.
        """
        from .streaming import stream_jsonl

        input_dir = Path(input_dir)
        db_path = Path(db_path)

        # Remove existing database
        if db_path.exists():
            db_path.unlink()

        index = cls(db_path)
        index._create_tables()

        # Find all JSONL files recursively
        jsonl_files = sorted(input_dir.rglob("*.jsonl"))
        jsonl_gz_files = sorted(input_dir.rglob("*.jsonl.gz"))
        all_files = jsonl_files + jsonl_gz_files

        logger.info(f"Found {len(all_files)} JSONL files in {input_dir}")

        total_count = 0
        batch_count = 0
        files_processed = 0
        files_skipped = 0

        for file_path in all_files:
            files_processed += 1
            file_count = 0

            try:
                logger.info(f"Processing file {files_processed}/{len(all_files)}: {file_path.name}")

                for record in stream_jsonl(file_path):
                    try:
                        doi, creators, related_ids = cls._extract_record_data(record)

                        if doi:
                            index._insert_record(doi, creators, related_ids)
                            file_count += 1
                            batch_count += 1

                            if batch_count >= batch_size:
                                index._conn.commit()
                                batch_count = 0
                    except Exception as e:
                        logger.warning(f"Error processing record in {file_path.name}: {e}")

                total_count += file_count

            except Exception as e:
                logger.warning(f"Skipping corrupted file {file_path.name}: {e}")
                files_skipped += 1

        index._conn.commit()
        logger.info(f"Index complete: {total_count:,} records from {files_processed - files_skipped} files")

        if files_skipped > 0:
            logger.warning(f"Skipped {files_skipped} corrupted files")

        return index

    @staticmethod
    def _extract_record_data(record: Dict[str, Any]) -> tuple:
        """Extract DOI, creators, and related identifiers from record.

        Handles both flat format and JSON:API format.

        Args:
            record: Record dictionary.

        Returns:
            Tuple of (doi, creators, related_identifiers).
        """
        # Handle JSON:API format (id + attributes)
        if "attributes" in record:
            attrs = record["attributes"]
            # DOI can be in record['id'] or attrs['doi']
            doi = record.get("id") or attrs.get("doi", "")
        else:
            attrs = record
            doi = record.get("doi", "")

        creators = attrs.get("creators", [])
        related_ids = attrs.get("relatedIdentifiers", [])

        return doi, creators, related_ids
