import tempfile
from pathlib import Path

import yaml

from datacite_enrichment.config import load_config, TransformerConfig
from datacite_enrichment.config.models import (
    SourceConfig,
    ResourceConfig,
    OutputConfig,
)


def test_source_config_from_dict():
    data = {"name": "Test", "contributorType": "Producer"}
    config = SourceConfig.from_dict(data)
    assert config.name == "Test"
    assert config.contributor_type == "Producer"


def test_load_config_from_yaml():
    config_data = {
        "enrichment": {
            "sources": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.1234/test",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDerivedFrom",
            }],
        },
        "doi_derivation": {"type": "direct"},
        "output": {"field": "relatedIdentifiers", "action": "insert"},
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_data, f)
        path = Path(f.name)

    try:
        config = load_config(path)
        assert isinstance(config, TransformerConfig)
        assert len(config.enrichment.sources) == 1
        assert len(config.enrichment.resources) == 1
        assert config.output.field == "relatedIdentifiers"
        assert config.output.action == "insert"
    finally:
        path.unlink()


def test_output_config_valid_actions():
    """OutputConfig accepts all valid action names."""
    valid_actions = ["update", "updateChild", "insert", "deleteChild"]
    for action in valid_actions:
        config = OutputConfig(field="test", action=action)
        assert config.action == action


def test_load_config_missing_file():
    import pytest
    with pytest.raises(FileNotFoundError):
        load_config(Path("/nonexistent/config.yaml"))


def test_resource_config_from_dict():
    """ResourceConfig parses camelCase keys."""
    data = {
        "relatedIdentifier": "10.1234/test",
        "relatedIdentifierType": "DOI",
        "relationType": "IsDocumentedBy",
        "resourceTypeGeneral": "Project",
    }
    config = ResourceConfig.from_dict(data)
    assert config.related_identifier == "10.1234/test"
    assert config.relation_type == "IsDocumentedBy"
    assert config.resource_type_general == "Project"
