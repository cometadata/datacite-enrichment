"""Factory for creating enrichment records."""

from typing import Any, Dict, List, Literal, Optional

from .record import (
    EnrichmentRecord,
    ProcessResource,
    Source,
    _iso_timestamp,
)


class EnrichmentBuilder:
    """Factory for creating enrichment records with consistent metadata."""

    def __init__(
        self,
        sources: List[Source],
        process_resources: List[ProcessResource],
        produced: Optional[str] = None
    ):
        """Initialize the builder.

        Args:
            sources: List of source contributors for all created enrichments.
            process_resources: List of process resources for all created enrichments.
            produced: Optional production timestamp (defaults to now).
        """
        self.sources = sources
        self.process_resources = process_resources
        self.produced = produced or _iso_timestamp()
        self._timestamp = _iso_timestamp()

    def create(
        self,
        doi: str,
        action: Literal["update", "update_child", "insert_child", "delete_child"],
        field: str,
        original_value: Optional[Dict[str, Any]] = None,
        enriched_value: Optional[Dict[str, Any]] = None,
    ) -> EnrichmentRecord:
        """Create an enrichment record.

        Args:
            doi: Target DOI for the enrichment.
            action: Type of enrichment action.
            field: Top-level field being enriched.
            original_value: Original value (for update/delete actions).
            enriched_value: New/enriched value (for update/insert actions).

        Returns:
            New EnrichmentRecord.
        """
        return EnrichmentRecord(
            doi=doi,
            sources=self.sources,
            process_resources=self.process_resources,
            action=action,
            field=field,
            original_value=original_value,
            enriched_value=enriched_value,
            created=self._timestamp,
            updated=self._timestamp,
            produced=self.produced,
        )

    def create_insert_child(
        self,
        doi: str,
        field: str,
        enriched_value: Dict[str, Any],
    ) -> EnrichmentRecord:
        """Create an insert_child enrichment.

        Used for adding new items to array fields like relatedIdentifiers.

        Args:
            doi: Target DOI.
            field: Top-level array field.
            enriched_value: New item to insert.

        Returns:
            New EnrichmentRecord with insert_child action.
        """
        return self.create(
            doi=doi,
            action="insert_child",
            field=field,
            enriched_value=enriched_value,
        )

    def create_update_child(
        self,
        doi: str,
        field: str,
        original_value: Dict[str, Any],
        enriched_value: Dict[str, Any],
    ) -> EnrichmentRecord:
        """Create an update_child enrichment.

        Used for updating items within array fields like creators.

        Args:
            doi: Target DOI.
            field: Top-level array field.
            original_value: Original item to update.
            enriched_value: Updated item.

        Returns:
            New EnrichmentRecord with update_child action.
        """
        return self.create(
            doi=doi,
            action="update_child",
            field=field,
            original_value=original_value,
            enriched_value=enriched_value,
        )

    def create_update(
        self,
        doi: str,
        field: str,
        original_value: Dict[str, Any],
        enriched_value: Dict[str, Any],
    ) -> EnrichmentRecord:
        """Create an update enrichment.

        Used for replacing entire top-level fields.

        Args:
            doi: Target DOI.
            field: Top-level field to replace.
            original_value: Original field value.
            enriched_value: New field value.

        Returns:
            New EnrichmentRecord with update action.
        """
        return self.create(
            doi=doi,
            action="update",
            field=field,
            original_value=original_value,
            enriched_value=enriched_value,
        )

    def create_delete_child(
        self,
        doi: str,
        field: str,
        original_value: Dict[str, Any],
    ) -> EnrichmentRecord:
        """Create a delete_child enrichment.

        Used for removing items from array fields.

        Args:
            doi: Target DOI.
            field: Top-level array field.
            original_value: Item to delete.

        Returns:
            New EnrichmentRecord with delete_child action.
        """
        return self.create(
            doi=doi,
            action="delete_child",
            field=field,
            original_value=original_value,
        )
