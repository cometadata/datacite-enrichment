"""Base converter classes and protocols."""

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Protocol, runtime_checkable

from ..config import TransformerConfig
from ..core.enrichment import (
    Affiliation,
    EnrichmentRecord,
    NameIdentifier,
    ProcessResource,
    Source,
)
from ..core.enrichment.builder import EnrichmentBuilder
from ..core.records.indexing import RecordsIndex
from ..core.identifiers.doi import extract_doi_with_pattern, normalize_doi
from ..core.exceptions import EnrichmentError


class ConversionError(EnrichmentError):
    """Errors during external data conversion."""
    pass


@runtime_checkable
class BaseConverter(Protocol):
    """Protocol for converters."""

    def convert(self, input_path: Path) -> Iterator[EnrichmentRecord]:
        """Convert external data to enrichment records."""
        ...


@dataclass
class TransformResult:
    """Result of transforming a single input record."""
    enrichments: List[EnrichmentRecord] = field(default_factory=list)
    skipped: bool = False
    skip_reason: Optional[str] = None
    warnings: List[str] = field(default_factory=list)

    @classmethod
    def skip(cls, reason: str) -> "TransformResult":
        """Create a skipped result.

        Args:
            reason: Reason for skipping.

        Returns:
            TransformResult marked as skipped.
        """
        return cls(skipped=True, skip_reason=reason)

    @classmethod
    def success(
        cls,
        enrichments: List[EnrichmentRecord],
        warnings: Optional[List[str]] = None
    ) -> "TransformResult":
        """Create a successful result.

        Args:
            enrichments: List of enrichment records created.
            warnings: Optional list of warning messages.

        Returns:
            TransformResult with enrichments.
        """
        return cls(enrichments=enrichments, warnings=warnings or [])


@dataclass
class SkipRecord:
    """Record of a skipped input with details."""
    doi: Optional[str]
    reason: str
    details: Optional[str] = None
    input_data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            "doi": self.doi,
            "reason": self.reason,
        }
        if self.details:
            result["details"] = self.details
        if self.input_data:
            result["input"] = self.input_data
        return result


@dataclass
class TransformStats:
    """Statistics from transformation process."""
    processed: int = 0
    enrichments_created: int = 0
    skipped_no_doi: int = 0
    skipped_no_record: int = 0
    skipped_no_match: int = 0
    skipped_no_creators: int = 0
    skipped_no_predictions: int = 0
    skipped_empty_names: int = 0
    skipped_empty_affiliations: int = 0
    skipped_empty_affiliation_text: int = 0
    skipped_duplicate: int = 0
    skipped_filter: int = 0
    warnings: int = 0
    skip_log: List[SkipRecord] = field(default_factory=list)
    warning_log: List[str] = field(default_factory=list)

    def record_skip(
        self,
        reason: str,
        doi: Optional[str] = None,
        details: Optional[str] = None,
        input_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Record a skip with the given reason and optional details."""
        key = f"skipped_{reason}"
        if hasattr(self, key):
            setattr(self, key, getattr(self, key) + 1)

        self.skip_log.append(SkipRecord(
            doi=doi,
            reason=reason,
            details=details,
            input_data=input_data,
        ))

    def record_warning(self, message: str) -> None:
        """Record a warning message."""
        self.warnings += 1
        self.warning_log.append(message)

    def to_dict(self) -> Dict[str, Any]:
        """Convert stats to dictionary."""
        return {
            "processed": self.processed,
            "enrichments_created": self.enrichments_created,
            "skipped_no_doi": self.skipped_no_doi,
            "skipped_no_record": self.skipped_no_record,
            "skipped_no_match": self.skipped_no_match,
            "skipped_no_creators": self.skipped_no_creators,
            "skipped_no_predictions": self.skipped_no_predictions,
            "skipped_empty_names": self.skipped_empty_names,
            "skipped_empty_affiliations": self.skipped_empty_affiliations,
            "skipped_empty_affiliation_text": self.skipped_empty_affiliation_text,
            "skipped_duplicate": self.skipped_duplicate,
            "skipped_filter": self.skipped_filter,
            "warnings": self.warnings,
        }

    def summary(self) -> str:
        """Get a summary string of the stats."""
        total_skipped = (
            self.skipped_no_doi +
            self.skipped_no_record +
            self.skipped_no_match +
            self.skipped_no_creators +
            self.skipped_no_predictions +
            self.skipped_empty_names +
            self.skipped_empty_affiliations +
            self.skipped_empty_affiliation_text +
            self.skipped_duplicate +
            self.skipped_filter
        )
        return (
            f"Processed: {self.processed:,}, "
            f"Enrichments: {self.enrichments_created:,}, "
            f"Skipped: {total_skipped:,}, "
            f"Warnings: {self.warnings:,}"
        )

    def get_skip_log(self) -> List[Dict[str, Any]]:
        """Get skip log as list of dicts for JSON export."""
        return [s.to_dict() for s in self.skip_log]

    def get_warning_log(self) -> List[str]:
        """Get all warning messages."""
        return self.warning_log


class BaseTransformer(ABC):
    """Base class for all enrichment transformers.

    Subclasses must implement:
    - derive_doi: Extract target DOI from input record
    - transform: Transform input record to enrichment records
    """

    def __init__(
        self,
        config: TransformerConfig,
        records_index: RecordsIndex,
        logger: Optional[logging.Logger] = None,
    ):
        """Initialize the transformer.

        Args:
            config: Transformer configuration.
            records_index: Index of existing DataCite records.
            logger: Optional logger instance.
        """
        self.config = config
        self.records_index = records_index
        self.logger = logger or logging.getLogger(self.__class__.__name__)

        # Convert config objects to enrichment objects
        sources = self._build_sources(config)
        process_resources = self._build_process_resources(config)

        self.builder = EnrichmentBuilder(
            sources=sources,
            process_resources=process_resources,
        )
        self.stats = TransformStats()

    def _build_sources(self, config: TransformerConfig) -> List[Source]:
        """Convert source configs to Source objects."""
        sources = []
        for src_cfg in config.enrichment.sources:
            name_identifiers = [
                NameIdentifier(
                    name_identifier=ni.name_identifier,
                    name_identifier_scheme=ni.name_identifier_scheme,
                    scheme_uri=ni.scheme_uri,
                )
                for ni in src_cfg.name_identifiers
            ]
            affiliations = [
                Affiliation(
                    name=aff.name,
                    affiliation_identifier=aff.affiliation_identifier,
                    affiliation_identifier_scheme=aff.affiliation_identifier_scheme,
                    scheme_uri=aff.scheme_uri,
                )
                for aff in src_cfg.affiliation
            ]
            sources.append(Source(
                name=src_cfg.name,
                contributor_type=src_cfg.contributor_type,
                name_type=src_cfg.name_type,
                given_name=src_cfg.given_name,
                family_name=src_cfg.family_name,
                name_identifiers=name_identifiers,
                affiliation=affiliations,
            ))
        return sources

    def _build_process_resources(self, config: TransformerConfig) -> List[ProcessResource]:
        """Convert process resource configs to ProcessResource objects."""
        return [
            ProcessResource(
                related_identifier=pr.related_identifier,
                related_identifier_type=pr.related_identifier_type,
                relation_type=pr.relation_type,
                resource_type_general=pr.resource_type_general,
                related_metadata_scheme=pr.related_metadata_scheme,
                scheme_uri=pr.scheme_uri,
                scheme_type=pr.scheme_type,
            )
            for pr in config.enrichment.process_resources
        ]

    def derive_doi(self, input_record: Dict[str, Any]) -> Optional[str]:
        """Derive target DOI from input record.

        Uses configuration to determine how to extract/transform the DOI.

        Args:
            input_record: Input record from enrichment source.

        Returns:
            Target DOI or None if cannot be derived.
        """
        doi_config = self.config.doi_derivation

        if doi_config.type == "direct":
            field = self.config.input.target_doi_field
            if not field:
                return None
            doi = input_record.get(field, "")
            return normalize_doi(doi) if doi else None

        elif doi_config.type == "transform":
            value = input_record.get(doi_config.source_field, "")
            if not value:
                return None
            return extract_doi_with_pattern(
                value,
                doi_config.pattern,
                doi_config.template
            )

        return None

    @abstractmethod
    def transform(self, input_record: Dict[str, Any]) -> TransformResult:
        """Transform a single input record to enrichment records.

        Args:
            input_record: Input record from enrichment source.

        Returns:
            TransformResult with enrichments or skip information.
        """
        pass

    def process_stream(
        self,
        input_stream: Iterator[Dict[str, Any]],
        capture_skipped_input: bool = False,
    ) -> Iterator[EnrichmentRecord]:
        """Process a stream of input records, yielding enrichment records.

        Args:
            input_stream: Iterator of input records.
            capture_skipped_input: If True, store full input data for skipped records.

        Yields:
            EnrichmentRecord instances.
        """
        for input_record in input_stream:
            self.stats.processed += 1

            result = self.transform(input_record)

            if result.skipped:
                doi = self.derive_doi(input_record)
                self.stats.record_skip(
                    reason=result.skip_reason,
                    doi=doi,
                    details=result.warnings[0] if result.warnings else None,
                    input_data=input_record if capture_skipped_input else None,
                )
                if result.skip_reason == "no_record":
                    self.logger.debug(f"No record found for DOI: {doi}")
                continue

            for warning in result.warnings:
                self.logger.warning(warning)
                self.stats.record_warning(warning)

            for enrichment in result.enrichments:
                self.stats.enrichments_created += 1
                yield enrichment

            # Log progress periodically
            if self.stats.processed % 10000 == 0:
                self.logger.info(f"Progress: {self.stats.summary()}")

    def check_filter(
        self,
        input_record: Dict[str, Any],
        filter_config: Dict[str, Any]
    ) -> bool:
        """Check if a record passes a filter.

        Args:
            input_record: Input record to check.
            filter_config: Filter configuration.

        Returns:
            True if record passes filter, False otherwise.
        """
        filter_type = filter_config.get("type")

        if filter_type == "confidence_threshold":
            field = filter_config.get("field", "confidence")
            min_value = filter_config.get("min_value", 0.0)
            value = input_record.get(field, 0.0)
            return value >= min_value

        elif filter_type == "not_null":
            field = filter_config.get("field")
            value = input_record.get(field)
            return value is not None

        elif filter_type == "in_values":
            field = filter_config.get("field")
            values = filter_config.get("values", [])
            value = input_record.get(field)
            return value in values

        return True

    def get_stats(self) -> TransformStats:
        """Get transformation statistics.

        Returns:
            Current TransformStats.
        """
        return self.stats

    def reset_stats(self) -> None:
        """Reset transformation statistics."""
        self.stats = TransformStats()
