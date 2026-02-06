"""Exception hierarchy for enrichment operations."""


class EnrichmentError(Exception):
    pass


class NameMatchingError(EnrichmentError):
    pass


class IdentifierError(EnrichmentError):
    pass


class UrlExtractionError(EnrichmentError):
    pass


class RecordStreamingError(EnrichmentError):
    pass
