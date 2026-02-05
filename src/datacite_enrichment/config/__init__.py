"""Configuration loading and models for enrichment converters."""

from .loader import load_config
from .models import (
    NameIdentifierConfig,
    AffiliationConfig,
    SourceConfig,
    ResourceConfig,
    ProcessResourceConfig,  # Backwards compatibility alias
    EnrichmentConfig,
    DOIDerivation,
    InputConfig,
    OutputConfig,
    FilterConfig,
    MappingConfig,
    NameMatchingConfig,
    CreatorMatchingConfig,
    TransformerConfig,
)

__all__ = [
    "load_config",
    "NameIdentifierConfig",
    "AffiliationConfig",
    "SourceConfig",
    "ResourceConfig",
    "ProcessResourceConfig",  # Backwards compatibility alias
    "EnrichmentConfig",
    "DOIDerivation",
    "InputConfig",
    "OutputConfig",
    "FilterConfig",
    "MappingConfig",
    "NameMatchingConfig",
    "CreatorMatchingConfig",
    "TransformerConfig",
]
