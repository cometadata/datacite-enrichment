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
    """Minimal record data needed for enrichment reconciliation.

    Only stores the fields necessary for matching and duplicate detection,
    rather than the full record, to minimize memory usage.
    """
    doi: str
    creators: List[Dict[str, Any]] = field(default_factory=list)
    related_identifiers: List[Dict[str, Any]] = field(default_factory=list)

    @classmethod
    def from_record(cls, record: Dict[str, Any]) -> "MinimalRecord":
        """Extract minimal record from full DataCite record.

        Args:
            record: Full DataCite record (JSON:API format or flat attributes).

        Returns:
            MinimalRecord with only needed fields.
        """
        # Handle both JSON:API format and flat format
        if "attributes" in record:
            attrs = record["attributes"]
        else:
            attrs = record

        doi = normalize_doi(attrs.get("doi", ""))

        # Extract creators
        creators = attrs.get("creators", [])

        # Extract related identifiers
        related_ids = attrs.get("relatedIdentifiers", [])

        return cls(
            doi=doi,
            creators=creators,
            related_identifiers=related_ids,
        )


@dataclass
class ParsedEnrichment:
    """Parsed enrichment ready for merging.

    Contains all metadata needed for both applying the enrichment
    and preserving provenance in the output.
    """
    contributors: List[Dict[str, Any]]
    resources: List[Dict[str, Any]]
    action: str  # "insert", "updateChild", "update", "deleteChild"
    field: str
    original_value: Optional[Any]
    enriched_value: Optional[Any]

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ParsedEnrichment":
        """Parse enrichment from dictionary.

        Args:
            data: Enrichment record dictionary.

        Returns:
            ParsedEnrichment instance.
        """
        return cls(
            contributors=data.get("contributors", []),
            resources=data.get("resources", []),
            action=data.get("action", ""),
            field=data.get("field", ""),
            original_value=data.get("originalValue"),
            enriched_value=data.get("enrichedValue"),
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization.

        Returns:
            Dictionary representation with full metadata.
        """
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
    """Memory-efficient index of enrichments by DOI.

    Supports building from multiple enrichment files and tracking
    DOI presence across files for union/intersection/primary logic.
    """

    def __init__(self):
        """Initialize empty enrichment index."""
        self._enrichments: Dict[str, List[ParsedEnrichment]] = {}
        self._file_dois: List[Set[str]] = []  # DOIs per file for intersection
        self._file_paths: List[Path] = []  # File paths in order
        self._file_count = 0
        self._primary_path: Optional[Path] = None

    def add_enrichment_file(self, file_path: Union[str, Path]) -> int:
        """Stream enrichments from file and add to index.

        Args:
            file_path: Path to enrichment JSONL file.

        Returns:
            Count of enrichments added from this file.

        Raises:
            FileNotFoundError: If file doesn't exist.
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Enrichment file not found: {file_path}")

        logger.info(f"Loading enrichments from {file_path}")

        count = 0
        validation_errors = 0
        file_dois: Set[str] = set()

        for enrichment_data in stream_jsonl(file_path):
            try:
                # Validate against schema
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
        """Set which file is the primary file for 'primary' mode.

        Args:
            file_path: Path to the primary enrichment file.

        Raises:
            ValueError: If file has not been loaded.
        """
        file_path = Path(file_path).resolve()
        for loaded_path in self._file_paths:
            if loaded_path.resolve() == file_path:
                self._primary_path = loaded_path
                return
        raise ValueError(f"Primary file not found in loaded files: {file_path}")

    def get_enrichments(self, doi: str) -> List[ParsedEnrichment]:
        """Get all enrichments for a DOI.

        Args:
            doi: DOI to look up.

        Returns:
            List of enrichments for the DOI, empty if not found.
        """
        return self._enrichments.get(normalize_doi(doi), [])

    def has_doi(self, doi: str) -> bool:
        """Check if DOI has any enrichments.

        Args:
            doi: DOI to check.

        Returns:
            True if DOI has enrichments.
        """
        return normalize_doi(doi) in self._enrichments

    def get_doi_set(self, mode: str) -> Set[str]:
        """Get DOIs based on merge mode.

        Args:
            mode: "union" (DOIs in ANY file), "intersection" (DOIs in ALL files),
                  or "primary" (DOIs in the primary file only).

        Returns:
            Set of DOIs matching the mode criteria.

        Raises:
            ValueError: If mode is invalid or primary mode used without setting primary file.
        """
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
        """All DOIs with enrichments (union of all files)."""
        return set(self._enrichments.keys())

    @property
    def doi_count(self) -> int:
        """Number of unique DOIs with enrichments."""
        return len(self._enrichments)

    @property
    def enrichment_count(self) -> int:
        """Total number of enrichments across all DOIs."""
        return sum(len(enrichments) for enrichments in self._enrichments.values())

    @property
    def file_count(self) -> int:
        """Number of enrichment files loaded."""
        return self._file_count

    @property
    def primary_path(self) -> Optional[Path]:
        """Path to the primary file, if set."""
        return self._primary_path

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the index.

        Returns:
            Dictionary with index statistics.
        """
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
