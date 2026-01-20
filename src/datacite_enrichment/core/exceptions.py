"""Exception hierarchy for enrichment operations."""


class EnrichmentError(Exception):
    """Base exception for enrichment operations."""
    pass


class NameMatchingError(EnrichmentError):
    """Errors during name normalization or matching."""
    pass


class IdentifierError(EnrichmentError):
    """Invalid or unparseable identifiers (DOI, arXiv)."""
    pass


class UrlExtractionError(EnrichmentError):
    """Errors extracting or validating URLs."""
    pass


class RecordStreamingError(EnrichmentError):
    """Errors reading/writing record streams."""
    pass
