# src/datacite_enrichment/merging/__init__.py
"""Merging module for combining enrichments with records."""

from .merger import MergeError, MergeStats, Merger, merge_enrichments
from .actions import MergeActionHandler, find_matching_child

__all__ = [
    "MergeError",
    "MergeStats",
    "Merger",
    "merge_enrichments",
    "MergeActionHandler",
    "find_matching_child",
]
