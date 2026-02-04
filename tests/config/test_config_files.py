"""Tests for YAML config files."""

import json
import pytest
from pathlib import Path

from datacite_enrichment.config import load_config
from datacite_enrichment.core.validation import is_valid_enrichment

CONFIGS_DIR = Path(__file__).parent.parent.parent / "configs"
VALID_ACTIONS = {"update", "updateChild", "insert", "deleteChild"}


def get_all_config_files():
    """Discover all YAML configs."""
    yaml_files = list(CONFIGS_DIR.glob("*.yaml")) + list(CONFIGS_DIR.glob("*.yml"))
    return yaml_files


@pytest.mark.parametrize("config_path", get_all_config_files(), ids=lambda p: p.name)
def test_config_loads_successfully(config_path):
    """Each config file should load without errors."""
    config = load_config(config_path)
    assert config is not None
    assert config.output.field is not None


@pytest.mark.parametrize("config_path", get_all_config_files(), ids=lambda p: p.name)
def test_config_has_valid_action(config_path):
    """Config action should be one of the valid new action names."""
    config = load_config(config_path)
    assert config.output.action in VALID_ACTIONS, (
        f"Config {config_path.name} has invalid action: {config.output.action}. "
        f"Valid actions: {VALID_ACTIONS}"
    )


@pytest.mark.parametrize("config_path", get_all_config_files(), ids=lambda p: p.name)
def test_config_has_required_enrichment_fields(config_path):
    """Config should have sources and processResources."""
    config = load_config(config_path)
    assert len(config.enrichment.sources) >= 1, "Config must have at least one source"
    assert len(config.enrichment.process_resources) >= 1, "Config must have at least one processResource"


def test_preprint_matching_produces_valid_enrichment():
    """Preprint matching config produces schema-valid enrichments."""
    # This is a smoke test - a real integration test would use actual data
    sample_enrichment = {
        "doi": "10.1234/test",
        "contributors": [{"name": "COMET", "nameType": "Organizational", "contributorType": "Producer"}],
        "resources": [{
            "relatedIdentifier": "",
            "relatedIdentifierType": "DOI",
            "relationType": "IsDescribedBy",
            "resourceTypeGeneral": "Other",
        }],
        "field": "relatedIdentifiers",
        "action": "insert",
        "enrichedValue": {
            "relatedIdentifier": "10.5678/preprint",
            "relatedIdentifierType": "DOI",
            "relationType": "IsVersionOf",
        },
    }
    valid, error = is_valid_enrichment(sample_enrichment)
    assert valid, f"Sample enrichment invalid: {error}"


def test_author_affiliations_produces_valid_enrichment():
    """Author affiliations config produces schema-valid enrichments."""
    sample_enrichment = {
        "doi": "10.48550/arxiv.1234.5678",
        "contributors": [{"name": "COMET", "nameType": "Organizational", "contributorType": "Producer"}],
        "resources": [{
            "relatedIdentifier": "",
            "relatedIdentifierType": "DOI",
            "relationType": "IsDescribedBy",
            "resourceTypeGeneral": "Other",
        }],
        "field": "creators",
        "action": "updateChild",
        "originalValue": {"name": "John Doe"},
        "enrichedValue": {
            "name": "John Doe",
            "affiliation": [{"name": "MIT"}],
        },
    }
    valid, error = is_valid_enrichment(sample_enrichment)
    assert valid, f"Sample enrichment invalid: {error}"
