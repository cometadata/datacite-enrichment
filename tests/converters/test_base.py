from datacite_enrichment.converters.base import BaseConverter, ConversionError
from datacite_enrichment.core.exceptions import EnrichmentError


def test_conversion_error_inherits():
    err = ConversionError("test error")
    assert isinstance(err, EnrichmentError)


def test_base_converter_protocol():
    from typing import runtime_checkable, Protocol
    assert hasattr(BaseConverter, "convert")


def test_base_transformer_builds_with_new_param_names():
    """BaseTransformer._build_sources uses contributors/resources internally."""
    from unittest.mock import MagicMock
    from datacite_enrichment.converters.base import BaseTransformer
    from datacite_enrichment.config.models import (
        TransformerConfig,
        EnrichmentConfig,
        SourceConfig,
        ProcessResourceConfig,
        InputConfig,
        OutputConfig,
        DOIDerivation,
    )

    config = TransformerConfig(
        enrichment=EnrichmentConfig(
            sources=[SourceConfig(name="Test", contributor_type="Producer")],
            process_resources=[ProcessResourceConfig(
                related_identifier="10.1234/test",
                related_identifier_type="DOI",
                relation_type="IsDescribedBy",
            )],
        ),
        input=InputConfig(),
        doi_derivation=DOIDerivation(type="direct"),
        output=OutputConfig(field="relatedIdentifiers", action="insert"),
        mapping=[],
    )

    records_index = MagicMock()

    # Create a concrete subclass for testing
    class TestTransformer(BaseTransformer):
        def transform(self, input_record):
            return None

    transformer = TestTransformer(config, records_index)

    # Builder should have contributors and resources (new names)
    assert hasattr(transformer.builder, 'contributors')
    assert hasattr(transformer.builder, 'resources')
    assert len(transformer.builder.contributors) == 1
    assert len(transformer.builder.resources) == 1
