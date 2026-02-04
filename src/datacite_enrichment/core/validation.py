"""Validation utilities for enrichment records."""

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import jsonschema

# Schema path relative to this file
_SCHEMA_PATH = Path(__file__).parent.parent.parent.parent / "enrichment_input_schema.json"
_SCHEMA: Optional[Dict[str, Any]] = None


def _get_schema() -> Dict[str, Any]:
    """Load and cache the enrichment schema.

    Returns:
        The JSON schema as a dictionary.

    Raises:
        FileNotFoundError: If schema file doesn't exist.
    """
    global _SCHEMA
    if _SCHEMA is None:
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            _SCHEMA = json.load(f)
    return _SCHEMA


def validate_enrichment(enrichment: Dict[str, Any]) -> None:
    """Validate enrichment against schema.

    Args:
        enrichment: Enrichment record dictionary.

    Raises:
        jsonschema.ValidationError: If enrichment is invalid.
    """
    jsonschema.validate(enrichment, _get_schema())


def is_valid_enrichment(enrichment: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Check if enrichment is valid.

    Args:
        enrichment: Enrichment record dictionary.

    Returns:
        Tuple of (is_valid, error_message). error_message is None if valid.
    """
    try:
        validate_enrichment(enrichment)
        return True, None
    except jsonschema.ValidationError as e:
        return False, str(e.message)
