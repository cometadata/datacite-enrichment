"""Converters for external data sources."""

from .base import (
    BaseConverter,
    BaseTransformer,
    ConversionError,
    SkipRecord,
    TransformResult,
    TransformStats,
)
from .author_affiliations import AuthorAffiliationsTransformer
from .fulltext_urls import FulltextUrlsTransformer
from .preprint_matching import PreprintMatchingTransformer
from .resource_type import ResourceTypeTransformer

__all__ = [
    "BaseConverter",
    "BaseTransformer",
    "ConversionError",
    "FulltextUrlsTransformer",
    "SkipRecord",
    "TransformResult",
    "TransformStats",
    "AuthorAffiliationsTransformer",
    "PreprintMatchingTransformer",
    "ResourceTypeTransformer",
]
