"""SQLite-backed index for DataCite records."""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from tqdm import tqdm

from .indexing import MinimalRecord
from ..identifiers.doi import normalize_doi

logger = logging.getLogger(__name__)


class RecordsSQLiteIndex:

    def __init__(self, db_path: Union[str, Path]):
        self.db_path = Path(db_path)
        self._conn: Optional[sqlite3.Connection] = None
        self._connect()

    def _connect(self) -> None:
        self._conn = sqlite3.connect(str(self.db_path))
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")

    def _create_tables(self) -> None:
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS records (
                doi TEXT PRIMARY KEY,
                creators TEXT,
                related_identifiers TEXT,
                attributes TEXT
            )
        """)
        self._conn.commit()

    def _insert_record(
        self,
        doi: str,
        creators: List[Dict[str, Any]],
        related_identifiers: List[Dict[str, Any]],
        attributes: Optional[Dict[str, Any]] = None,
    ) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO records (doi, creators, related_identifiers, attributes) VALUES (?, ?, ?, ?)",
            (
                normalize_doi(doi),
                json.dumps(creators),
                json.dumps(related_identifiers),
                json.dumps(attributes) if attributes is not None else None,
            )
        )

    def has_doi(self, doi: str) -> bool:
        cursor = self._conn.execute(
            "SELECT 1 FROM records WHERE doi = ?",
            (normalize_doi(doi),)
        )
        return cursor.fetchone() is not None

    def get_record(self, doi: str) -> Optional[MinimalRecord]:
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
        record = self.get_record(doi)
        return record.creators if record else []

    def get_related_identifiers(self, doi: str) -> List[Dict[str, Any]]:
        record = self.get_record(doi)
        return record.related_identifiers if record else []

    def get_field(self, doi: str, field_name: str) -> Optional[Any]:
        cursor = self._conn.execute(
            "SELECT attributes FROM records WHERE doi = ?",
            (normalize_doi(doi),)
        )
        row = cursor.fetchone()
        if row is None:
            return None
        if row[0] is None:
            return None
        attrs = json.loads(row[0])
        return attrs.get(field_name)

    def has_related_identifier(
        self,
        doi: str,
        related_id: str,
        relation_type: Optional[str] = None
    ) -> bool:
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
        cursor = self._conn.execute("SELECT COUNT(*) FROM records")
        return cursor.fetchone()[0]

    @property
    def is_built(self) -> bool:
        try:
            cursor = self._conn.execute("SELECT COUNT(*) FROM records")
            return cursor.fetchone()[0] > 0
        except sqlite3.OperationalError:
            return False

    def close(self) -> None:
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
        from .streaming import stream_jsonl

        input_path = Path(input_path)
        db_path = Path(db_path)

        if db_path.exists():
            db_path.unlink()

        index = cls(db_path)
        index._create_tables()

        count = 0
        batch_count = 0

        logger.info(f"Building index from {input_path}")

        for record in tqdm(stream_jsonl(input_path), desc="Records", unit="rec"):
            doi, creators, related_ids, attrs = cls._extract_record_data(record)

            if doi:
                index._insert_record(doi, creators, related_ids, attributes=attrs)
                count += 1
                batch_count += 1

                if batch_count >= batch_size:
                    index._conn.commit()
                    batch_count = 0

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
        from .streaming import stream_jsonl

        input_dir = Path(input_dir)
        db_path = Path(db_path)

        if db_path.exists():
            db_path.unlink()

        index = cls(db_path)
        index._create_tables()

        jsonl_files = sorted(input_dir.rglob("*.jsonl"))
        jsonl_gz_files = sorted(input_dir.rglob("*.jsonl.gz"))
        all_files = jsonl_files + jsonl_gz_files

        logger.info(f"Found {len(all_files)} JSONL files in {input_dir}")

        total_count = 0
        batch_count = 0
        files_skipped = 0

        for file_path in tqdm(all_files, desc="Files", unit="file"):
            try:
                for record in stream_jsonl(file_path):
                    try:
                        doi, creators, related_ids, attrs = cls._extract_record_data(record)

                        if doi:
                            index._insert_record(doi, creators, related_ids, attributes=attrs)
                            total_count += 1
                            batch_count += 1

                            if batch_count >= batch_size:
                                index._conn.commit()
                                batch_count = 0
                    except Exception as e:
                        logger.warning(f"Error processing record in {file_path.name}: {e}")

            except Exception as e:
                logger.warning(f"Skipping corrupted file {file_path.name}: {e}")
                files_skipped += 1

        index._conn.commit()
        logger.info(f"Index complete: {total_count:,} records from {len(all_files) - files_skipped} files")

        if files_skipped > 0:
            logger.warning(f"Skipped {files_skipped} corrupted files")

        return index

    @staticmethod
    def _extract_record_data(record: Dict[str, Any]) -> tuple:
        """Handles both flat format and JSON:API format."""
        if "attributes" in record:
            attrs = record["attributes"]
            doi = record.get("id") or attrs.get("doi", "")
        else:
            attrs = record
            doi = record.get("doi", "")

        creators = attrs.get("creators", [])
        related_ids = attrs.get("relatedIdentifiers", [])

        return doi, creators, related_ids, attrs
