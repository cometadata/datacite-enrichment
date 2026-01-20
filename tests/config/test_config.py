import tempfile
from pathlib import Path

import yaml

from datacite_enrichment.config import load_config, TransformerConfig
from datacite_enrichment.config.models import (
    SourceConfig,
    ProcessResourceConfig,
    EnrichmentConfig,
    InputConfig,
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
            "processResources": [{
                "relatedIdentifier": "10.1234/test",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDerivedFrom",
            }],
        },
        "doi_derivation": {"type": "direct"},
        "output": {"field": "relatedIdentifiers", "action": "insert_child"},
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as f:
        yaml.dump(config_data, f)
        path = Path(f.name)

    try:
        config = load_config(path)
        assert isinstance(config, TransformerConfig)
        assert len(config.enrichment.sources) == 1
        assert config.output.field == "relatedIdentifiers"
    finally:
        path.unlink()


def test_load_config_missing_file():
    import pytest
    with pytest.raises(FileNotFoundError):
        load_config(Path("/nonexistent/config.yaml"))
