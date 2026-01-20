"""Orchestrates merging of enrichments with DataCite records."""

import gzip
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple, Union

from ..core.records.indexing import EnrichmentIndex, ParsedEnrichment
from .actions import MergeActionHandler
from ..core.identifiers.doi import normalize_doi
from ..core.exceptions import EnrichmentError

logger = logging.getLogger(__name__)


class MergeError(EnrichmentError):
    """Error during merge operations."""
    pass


@dataclass
class MergeStats:
    """Statistics from merge operation."""
    records_processed: int = 0
    records_modified: int = 0
    records_unmodified: int = 0
    enrichments_applied: int = 0
    enrichments_skipped: int = 0
    errors: int = 0
    skip_reasons: Dict[str, int] = field(default_factory=dict)
    error_log: List[Dict[str, Any]] = field(default_factory=list)

    def add_skip(self, reason: str) -> None:
        """Record a skipped enrichment."""
        self.enrichments_skipped += 1
        self.skip_reasons[reason] = self.skip_reasons.get(reason, 0) + 1

    def add_error(self, doi: str, error_type: str, message: str, enrichment: Optional[Dict] = None) -> None:
        """Record an error."""
        self.errors += 1
        self.error_log.append({
            "doi": doi,
            "error_type": error_type,
            "message": message,
            "enrichment": enrichment,
        })

    def summary(self) -> str:
        """Human-readable summary."""
        lines = [
            f"Records processed: {self.records_processed:,}",
            f"Records modified: {self.records_modified:,}",
            f"Records unmodified: {self.records_unmodified:,}",
            f"Enrichments applied: {self.enrichments_applied:,}",
            f"Enrichments skipped: {self.enrichments_skipped:,}",
            f"Errors: {self.errors:,}",
        ]
        if self.skip_reasons:
            lines.append("Skip reasons:")
            for reason, count in sorted(self.skip_reasons.items()):
                lines.append(f"  {reason}: {count:,}")
        return "\n".join(lines)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "records_processed": self.records_processed,
            "records_modified": self.records_modified,
            "records_unmodified": self.records_unmodified,
            "enrichments_applied": self.enrichments_applied,
            "enrichments_skipped": self.enrichments_skipped,
            "errors": self.errors,
            "skip_reasons": self.skip_reasons,
        }


class Merger:
    """Orchestrates merging of enrichments with records.

    Supports:
    - Multiple enrichment files
    - Union mode (DOIs in any file) or intersection mode (DOIs in all files)
    - Memory-efficient streaming processing
    - Full enrichment provenance preservation
    """

    def __init__(
        self,
        records_path: Union[str, Path],
        enrichment_paths: List[Union[str, Path]],
        mode: str = "union",
        primary_path: Optional[Union[str, Path]] = None,
        log_level: str = "INFO"
    ):
        """Initialize the merger.

        Args:
            records_path: Path to records.jsonl.gz file.
            enrichment_paths: List of enrichment JSONL file paths.
            mode: Merge mode - "union", "intersection", or "primary".
            primary_path: Path to primary file (required for "primary" mode).
            log_level: Logging level.

        Raises:
            ValueError: If mode is invalid or primary mode used without primary_path.
        """
        if mode not in ("union", "intersection", "primary"):
            raise ValueError(f"Invalid mode: {mode}. Must be 'union', 'intersection', or 'primary'")

        if mode == "primary" and primary_path is None:
            raise ValueError("primary mode requires --primary option to specify the primary file")

        self.records_path = Path(records_path)
        self.enrichment_paths = [Path(p) for p in enrichment_paths]
        self.mode = mode
        self.primary_path = Path(primary_path) if primary_path else None
        self._enrichment_index: Optional[EnrichmentIndex] = None
        self._stats = MergeStats()

        logging.basicConfig(level=getattr(logging, log_level))

    def build_enrichment_index(self) -> int:
        """Build index from all enrichment files.

        Returns:
            Total number of enrichments loaded.
        """
        self._enrichment_index = EnrichmentIndex()
        total = 0

        for path in self.enrichment_paths:
            count = self._enrichment_index.add_enrichment_file(path)
            total += count

        if self.primary_path:
            self._enrichment_index.set_primary_file(self.primary_path)

        logger.info(f"Loaded {total:,} enrichments from {len(self.enrichment_paths)} files")
        logger.info(f"Unique DOIs: {self._enrichment_index.doi_count:,}")

        if self.mode == "intersection":
            intersection_count = len(self._enrichment_index.get_doi_set("intersection"))
            logger.info(f"DOIs in all files (intersection): {intersection_count:,}")
        elif self.mode == "primary":
            primary_count = len(self._enrichment_index.get_doi_set("primary"))
            logger.info(f"DOIs in primary file ({self.primary_path.name}): {primary_count:,}")

        return total

    def merge(
        self,
        output_path: Union[str, Path],
        include_unenriched: bool = False
    ) -> MergeStats:
        """Merge enrichments with records.

        Args:
            output_path: Path for output JSONL file.
            include_unenriched: If True, include records with no enrichments.

        Returns:
            MergeStats with operation statistics.
        """
        output_path = Path(output_path)
        self._stats = MergeStats()

        if self._enrichment_index is None:
            self.build_enrichment_index()

        target_dois = self._enrichment_index.get_doi_set(self.mode)
        logger.info(f"Processing {len(target_dois):,} DOIs in {self.mode} mode")

        with open(output_path, "w", encoding="utf-8") as out_file:
            for record in self._stream_records():
                doi = self._get_record_doi(record)
                if not doi:
                    continue

                has_enrichments = doi in target_dois

                if has_enrichments:
                    enrichments = self._enrichment_index.get_enrichments(doi)
                    merged_record, enrichment_metadata = self._merge_record(record, enrichments)
                    merged_record["enrichments"] = enrichment_metadata

                    out_file.write(json.dumps(merged_record, ensure_ascii=False) + "\n")
                    self._stats.records_processed += 1

                    if enrichment_metadata:
                        self._stats.records_modified += 1
                    else:
                        self._stats.records_unmodified += 1

                elif include_unenriched:
                    record["enrichments"] = []
                    out_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    self._stats.records_processed += 1
                    self._stats.records_unmodified += 1

        logger.info(f"Merge complete. Output: {output_path}")
        logger.info(self._stats.summary())

        return self._stats

    def _stream_records(self) -> Iterator[Dict[str, Any]]:
        """Stream records from the records file.

        Yields:
            Individual record dictionaries.
        """
        if not self.records_path.exists():
            raise FileNotFoundError(f"Records file not found: {self.records_path}")

        if self.records_path.suffix == ".gz":
            open_func = lambda p: gzip.open(p, "rt", encoding="utf-8")
        else:
            open_func = lambda p: open(p, "r", encoding="utf-8")

        with open_func(self.records_path) as f:
            for line_num, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue

                try:
                    yield json.loads(line)
                except json.JSONDecodeError as e:
                    logger.warning(f"Invalid JSON at line {line_num}: {e}")

    def _get_record_doi(self, record: Dict[str, Any]) -> Optional[str]:
        """Extract and normalize DOI from record.

        Args:
            record: Record dictionary.

        Returns:
            Normalized DOI or None.
        """
        # Handle JSON:API format
        if "attributes" in record:
            doi = record["attributes"].get("doi", "")
        else:
            doi = record.get("doi", "")

        return normalize_doi(doi) if doi else None

    def _merge_record(
        self,
        record: Dict[str, Any],
        enrichments: List[ParsedEnrichment]
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Apply enrichments to a single record.

        Args:
            record: Record to modify.
            enrichments: List of enrichments to apply.

        Returns:
            Tuple of (merged_record, enrichment_metadata_list).
        """
        # Make a deep copy to avoid modifying original
        merged = json.loads(json.dumps(record))
        applied_metadata: List[Dict[str, Any]] = []
        doi = self._get_record_doi(record) or ""

        for enrichment in enrichments:
            try:
                merged, was_applied, reason = MergeActionHandler.apply_enrichment(
                    merged, enrichment
                )

                if was_applied:
                    self._stats.enrichments_applied += 1
                    applied_metadata.append(enrichment.to_dict())
                else:
                    self._stats.add_skip(reason)
                    logger.debug(
                        f"Skipped enrichment for {doi}: {reason} "
                        f"(action={enrichment.action}, field={enrichment.field})"
                    )

            except Exception as e:
                self._stats.add_error(
                    doi=doi,
                    error_type="apply_error",
                    message=str(e),
                    enrichment=enrichment.to_dict()
                )
                logger.warning(f"Error applying enrichment to {doi}: {e}")

        return merged, applied_metadata

    def write_error_log(self, path: Union[str, Path]) -> None:
        """Write error log to file.

        Args:
            path: Path for error log JSONL file.
        """
        path = Path(path)
        with open(path, "w", encoding="utf-8") as f:
            for error in self._stats.error_log:
                f.write(json.dumps(error, ensure_ascii=False) + "\n")
        logger.info(f"Error log written to {path} ({len(self._stats.error_log)} errors)")

    @property
    def stats(self) -> MergeStats:
        """Get current merge statistics."""
        return self._stats


def merge_enrichments(
    records_path: Union[str, Path],
    enrichment_paths: List[Union[str, Path]],
    output_path: Union[str, Path],
    mode: str = "union",
    primary_path: Optional[Union[str, Path]] = None,
    include_unenriched: bool = False,
    error_log_path: Optional[Union[str, Path]] = None,
    log_level: str = "INFO"
) -> MergeStats:
    """Convenience function to merge enrichments with records.

    Args:
        records_path: Path to records.jsonl.gz file.
        enrichment_paths: List of enrichment JSONL file paths.
        output_path: Path for output JSONL file.
        mode: Merge mode - "union", "intersection", or "primary".
        primary_path: Path to primary file (required for "primary" mode).
        include_unenriched: If True, include records with no enrichments.
        error_log_path: Optional path for error log.
        log_level: Logging level.

    Returns:
        MergeStats with operation statistics.
    """
    merger = Merger(
        records_path=records_path,
        enrichment_paths=enrichment_paths,
        mode=mode,
        primary_path=primary_path,
        log_level=log_level
    )

    stats = merger.merge(
        output_path=output_path,
        include_unenriched=include_unenriched
    )

    if error_log_path and stats.errors > 0:
        merger.write_error_log(error_log_path)

    return stats
