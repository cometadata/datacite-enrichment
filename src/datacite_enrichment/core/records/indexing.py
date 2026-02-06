"""Indexes for DataCite records and enrichments."""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Union

from ..identifiers.doi import normalize_doi
from ..validation import is_valid_enrichment
from .streaming import stream_jsonl

logger = logging.getLogger(__name__)


@dataclass
class MinimalRecord:
    doi: str
    creators: List[Dict[str, Any]] = field(default_factory=list)
    related_identifiers: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_record(cls, record: Dict[str, Any]) -> "MinimalRecord":
        if "attributes" in record:
            attrs = record["attributes"]
        else:
            attrs = record

        doi = normalize_doi(attrs.get("doi", ""))
        creators = attrs.get("creators", [])
        related_ids = attrs.get("relatedIdentifiers", [])

        return cls(
            doi=doi,
            creators=creators,
            related_identifiers=related_ids,
        )


@dataclass
class ParsedEnrichment:
    contributors: List[Dict[str, Any]]
    resources: List[Dict[str, Any]]
    action: str  # "insert", "updateChild", "update", "deleteChild"
    field: str
    original_value: Optional[Any]
    enriched_value: Optional[Any]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ParsedEnrichment":
        return cls(
            contributors=data.get("contributors", []),
            resources=data.get("resources", []),
            action=data.get("action", ""),
            field=data.get("field", ""),
            original_value=data.get("originalValue"),
            enriched_value=data.get("enrichedValue"),
        )

    def to_dict(self) -> Dict[str, Any]:
        result = {
            "contributors": self.contributors,
            "resources": self.resources,
            "action": self.action,
            "field": self.field,
        }
        if self.original_value is not None:
            result["originalValue"] = self.original_value
        if self.enriched_value is not None:
            result["enrichedValue"] = self.enriched_value
        return result


class EnrichmentIndex:

    def __init__(self):
        self._enrichments: Dict[str, List[ParsedEnrichment]] = {}
        self._file_dois: List[Set[str]] = []  # DOIs per file for intersection
        self._file_paths: List[Path] = []  # File paths in order
        self._file_count = 0
        self._primary_path: Optional[Path] = None

    def add_enrichment_file(self, file_path: Union[str, Path]) -> int:
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Enrichment file not found: {file_path}")

        logger.info(f"Loading enrichments from {file_path}")

        count = 0
        validation_errors = 0
        file_dois: Set[str] = set()

        for enrichment_data in stream_jsonl(file_path):
            try:
                valid, error = is_valid_enrichment(enrichment_data)
                if not valid:
                    validation_errors += 1
                    doi = enrichment_data.get("doi", "unknown")
                    logger.warning(f"Invalid enrichment for DOI {doi}: {error}")
                    continue

                doi = normalize_doi(enrichment_data.get("doi", ""))
                if not doi:
                    logger.warning("Enrichment missing DOI, skipping")
                    continue

                parsed = ParsedEnrichment.from_dict(enrichment_data)

                if doi not in self._enrichments:
                    self._enrichments[doi] = []
                self._enrichments[doi].append(parsed)

                file_dois.add(doi)
                count += 1

                if count % 100000 == 0:
                    logger.info(f"Loaded {count:,} enrichments...")

            except Exception as e:
                logger.warning(f"Error parsing enrichment: {e}")

        self._file_dois.append(file_dois)
        self._file_paths.append(file_path)
        self._file_count += 1

        if validation_errors > 0:
            logger.warning(f"Skipped {validation_errors} invalid enrichments from {file_path.name}")

        logger.info(f"Loaded {count:,} enrichments for {len(file_dois):,} DOIs from {file_path.name}")
        return count

    def set_primary_file(self, file_path: Union[str, Path]) -> None:
        file_path = Path(file_path).resolve()
        for loaded_path in self._file_paths:
            if loaded_path.resolve() == file_path:
                self._primary_path = loaded_path
                return
        raise ValueError(f"Primary file not found in loaded files: {file_path}")

    def get_enrichments(self, doi: str) -> List[ParsedEnrichment]:
        return self._enrichments.get(normalize_doi(doi), [])

    def has_doi(self, doi: str) -> bool:
        return normalize_doi(doi) in self._enrichments

    def get_doi_set(self, mode: str) -> Set[str]:
        if mode not in ("union", "intersection", "primary"):
            raise ValueError(f"Invalid mode: {mode}. Must be 'union', 'intersection', or 'primary'")

        if not self._file_dois:
            return set()

        if mode == "union":
            return self.all_dois
        elif mode == "intersection":
            result = self._file_dois[0].copy()
            for doi_set in self._file_dois[1:]:
                result &= doi_set
            return result
        else:  # primary
            if self._primary_path is None:
                raise ValueError("Primary mode requires setting a primary file with set_primary_file()")
            # Find the index of the primary file
            for i, path in enumerate(self._file_paths):
                if path == self._primary_path:
                    return self._file_dois[i].copy()
            raise ValueError("Primary file not found in loaded files")

    @property
    def all_dois(self) -> Set[str]:
        return set(self._enrichments.keys())

    @property
    def doi_count(self) -> int:
        return len(self._enrichments)

    @property
    def enrichment_count(self) -> int:
        return sum(len(enrichments) for enrichments in self._enrichments.values())

    @property
    def file_count(self) -> int:
        return self._file_count

    @property
    def primary_path(self) -> Optional[Path]:
        return self._primary_path

    def get_stats(self) -> Dict[str, Any]:
        stats = {
            "file_count": self._file_count,
            "doi_count": self.doi_count,
            "enrichment_count": self.enrichment_count,
            "union_count": len(self.all_dois),
            "intersection_count": len(self.get_doi_set("intersection")) if self._file_count > 0 else 0,
        }
        if self._primary_path is not None:
            stats["primary_count"] = len(self.get_doi_set("primary"))
            stats["primary_file"] = str(self._primary_path.name)
        return stats
