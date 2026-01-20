# tests/merging/test_merger.py
"""Tests for MergeError exception inheritance."""

from datacite_enrichment.merging import MergeError
from datacite_enrichment.core.exceptions import EnrichmentError


def test_merge_error_inherits():
    """MergeError should inherit from EnrichmentError."""
    err = MergeError("test")
    assert isinstance(err, EnrichmentError)
