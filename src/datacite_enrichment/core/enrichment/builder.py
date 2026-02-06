"""Factory for creating enrichment records."""

from typing import Any, List, Literal, Optional

from .record import (
    EnrichmentRecord,
    Resource,
    Source,
)


class EnrichmentBuilder:
    """Factory for creating enrichment records with consistent metadata."""

    def __init__(
        self,
        contributors: List[Source],
        resources: List[Resource],
    ):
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
        return self.create(
            doi=doi,
            action="deleteChild",
            field=field,
            original_value=original_value,
        )
