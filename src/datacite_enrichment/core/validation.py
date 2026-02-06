"""Validation utilities for enrichment records."""

import json
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import jsonschema

_SCHEMA_PATH = Path(__file__).parent.parent.parent.parent / "enrichment_input_schema.json"
_SCHEMA: Optional[Dict[str, Any]] = None


def _get_schema() -> Dict[str, Any]:
    """Load and cache the enrichment schema."""
    global _SCHEMA
    if _SCHEMA is None:
        with open(_SCHEMA_PATH, "r", encoding="utf-8") as f:
            _SCHEMA = json.load(f)
    return _SCHEMA


def validate_enrichment(enrichment: Dict[str, Any]) -> None:
    """Validate enrichment against schema."""
    jsonschema.validate(enrichment, _get_schema())


def is_valid_enrichment(enrichment: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
    """Check if enrichment is valid, returning (is_valid, error_message)."""
    try:
        validate_enrichment(enrichment)
        return True, None
    except jsonschema.ValidationError as e:
        return False, str(e.message)
