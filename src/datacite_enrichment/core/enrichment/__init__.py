"""Enrichment data model."""
from .record import (
    NameIdentifier,
    Affiliation,
    Source,
    Resource,
    EnrichmentRecord,
    EnrichmentBatch,
    _iso_timestamp,
)
from .builder import EnrichmentBuilder

# Backward compatibility alias
ProcessResource = Resource

__all__ = [
    "NameIdentifier",
    "Affiliation",
    "Source",
    "Resource",
    "ProcessResource",  # Deprecated: use Resource instead
    "EnrichmentRecord",
    "EnrichmentBatch",
    "EnrichmentBuilder",
    "_iso_timestamp",
]
