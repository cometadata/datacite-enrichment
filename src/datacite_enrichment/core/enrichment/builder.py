"""Factory for creating enrichment records."""

from typing import Any, List, Literal, Optional

from .record import (
    EnrichmentRecord,
    ProcessResource,
    Source,
)


class EnrichmentBuilder:
    """Factory for creating enrichment records with consistent metadata."""

    def __init__(
        self,
        contributors: List[Source],
        resources: List[ProcessResource],
    ):
        """Initialize the builder.

        Args:
            contributors: List of source contributors for all created enrichments.
            resources: List of process resources for all created enrichments.
        """
        self.contributors = contributors
        self.resources = resources

    def create(
        self,
        doi: str,
        action: Literal["update", "updateChild", "insert", "deleteChild"],
        field: str,
        original_value: Optional[Any] = None,
        enriched_value: Optional[Any] = None,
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
            contributors=self.contributors,
            resources=self.resources,
            action=action,
            field=field,
            original_value=original_value,
            enriched_value=enriched_value,
        )

    def create_insert(
        self,
        doi: str,
        field: str,
        enriched_value: Any,
    ) -> EnrichmentRecord:
        """Create an insert enrichment.

        Used for adding new items to array fields like relatedIdentifiers.

        Args:
            doi: Target DOI.
            field: Top-level array field.
            enriched_value: New item to insert.

        Returns:
            New EnrichmentRecord with insert action.
        """
        return self.create(
            doi=doi,
            action="insert",
            field=field,
            enriched_value=enriched_value,
        )

    def create_update_child(
        self,
        doi: str,
        field: str,
        original_value: Any,
        enriched_value: Any,
    ) -> EnrichmentRecord:
        """Create an updateChild enrichment.

        Used for updating items within array fields like creators.

        Args:
            doi: Target DOI.
            field: Top-level array field.
            original_value: Original item to update.
            enriched_value: Updated item.

        Returns:
            New EnrichmentRecord with updateChild action.
        """
        return self.create(
            doi=doi,
            action="updateChild",
            field=field,
            original_value=original_value,
            enriched_value=enriched_value,
        )

    def create_update(
        self,
        doi: str,
        field: str,
        original_value: Any,
        enriched_value: Any,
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
        original_value: Any,
    ) -> EnrichmentRecord:
        """Create a deleteChild enrichment.

        Used for removing items from array fields.

        Args:
            doi: Target DOI.
            field: Top-level array field.
            original_value: Item to delete.

        Returns:
            New EnrichmentRecord with deleteChild action.
        """
        return self.create(
            doi=doi,
            action="deleteChild",
            field=field,
            original_value=original_value,
        )
