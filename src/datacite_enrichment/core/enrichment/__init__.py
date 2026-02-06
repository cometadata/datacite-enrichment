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

ProcessResource = Resource

__all__ = [
    "NameIdentifier",
    "Affiliation",
    "Source",
    "Resource",
    "ProcessResource",
    "EnrichmentRecord",
    "EnrichmentBatch",
    "EnrichmentBuilder",
    "_iso_timestamp",
]
