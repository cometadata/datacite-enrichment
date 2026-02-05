# src/datacite_enrichment/cli/commands/__init__.py
"""CLI command modules."""

from .build_index import build_index
from .convert import convert, batch
from .merge import merge
from .validate import validate_config, inspect_records

__all__ = [
    "build_index",
    "convert",
    "batch",
    "merge",
    "validate_config",
    "inspect_records",
]
