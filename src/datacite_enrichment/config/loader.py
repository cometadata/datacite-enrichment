"""Configuration loading and validation."""

from pathlib import Path

import yaml

from .models import TransformerConfig


def load_config(config_path: Path) -> TransformerConfig:
    """Load and validate YAML configuration file."""
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(config_path, "r") as f:
        data = yaml.safe_load(f)

    if not data:
        raise ValueError(f"Empty configuration file: {config_path}")

    required_keys = ["enrichment", "doi_derivation", "output"]
    for key in required_keys:
        if key not in data:
            raise ValueError(f"Missing required configuration key: {key}")

    return TransformerConfig.from_dict(data)
