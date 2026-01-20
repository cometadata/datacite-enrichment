from datacite_enrichment.converters.base import BaseConverter, ConversionError
from datacite_enrichment.core.exceptions import EnrichmentError


def test_conversion_error_inherits():
    err = ConversionError("test error")
    assert isinstance(err, EnrichmentError)


def test_base_converter_protocol():
    from typing import runtime_checkable, Protocol
    assert hasattr(BaseConverter, "convert")
