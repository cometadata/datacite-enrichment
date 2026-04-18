"""Tests for resource type enrichment with full subfield preservation."""

from unittest.mock import MagicMock

from datacite_enrichment.config.models import (
    DOIDerivation,
    EnrichmentConfig,
    InputConfig,
    MappingConfig,
    OutputConfig,
    ResourceConfig,
    SourceConfig,
    TransformerConfig,
)
from datacite_enrichment.converters.resource_type import ResourceTypeTransformer


def _make_config():
    return TransformerConfig(
        enrichment=EnrichmentConfig(
            sources=[SourceConfig(name="Test", contributor_type="Producer")],
            resources=[ResourceConfig(
                related_identifier="10.1234/project",
                related_identifier_type="DOI",
                relation_type="IsDocumentedBy",
                resource_type_general="Project",
            )],
        ),
        input=InputConfig(format="json_array", target_doi_field="doi"),
        doi_derivation=DOIDerivation(type="direct"),
        output=OutputConfig(field="types", action="update"),
        mapping=[MappingConfig(source_field="inferredResourceTypeGeneral")],
    )


def test_enriched_value_preserves_all_types_subfields():
    """enrichedValue preserves all types subfields, only resourceTypeGeneral changes."""
    index = MagicMock()
    index.has_doi.return_value = True
    index.get_field.return_value = {
        "resourceType": "Journal article",
        "resourceTypeGeneral": "Text",
        "bibtex": "article",
        "citeproc": "article-journal",
        "ris": "JOUR",
        "schemaOrg": "ScholarlyArticle",
    }
    transformer = ResourceTypeTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "resourceTypeGeneral": "Text",
        "inferredResourceTypeGeneral": "JournalArticle",
    }

    result = transformer.transform(input_record)
    assert not result.skipped
    assert len(result.enrichments) == 1

    enriched = result.enrichments[0].enriched_value
    assert enriched["resourceTypeGeneral"] == "JournalArticle"
    assert enriched["resourceType"] == "Journal article"
    assert enriched["bibtex"] == "article"
    assert enriched["citeproc"] == "article-journal"
    assert enriched["ris"] == "JOUR"
    assert enriched["schemaOrg"] == "ScholarlyArticle"


def test_original_value_is_complete_types_object():
    """originalValue is the complete types object from the record."""
    index = MagicMock()
    index.has_doi.return_value = True
    index.get_field.return_value = {
        "resourceType": "Dataset",
        "resourceTypeGeneral": "Dataset",
        "bibtex": "misc",
    }
    transformer = ResourceTypeTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "resourceTypeGeneral": "Dataset",
        "inferredResourceTypeGeneral": "Software",
    }

    result = transformer.transform(input_record)
    assert not result.skipped

    original = result.enrichments[0].original_value
    assert original["resourceType"] == "Dataset"
    assert original["resourceTypeGeneral"] == "Dataset"
    assert original["bibtex"] == "misc"


def test_enriched_value_does_not_mutate_original():
    """Modifying enrichedValue does not affect originalValue."""
    index = MagicMock()
    index.has_doi.return_value = True
    index.get_field.return_value = {
        "resourceType": "Journal article",
        "resourceTypeGeneral": "Text",
    }
    transformer = ResourceTypeTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "resourceTypeGeneral": "Text",
        "inferredResourceTypeGeneral": "JournalArticle",
    }

    result = transformer.transform(input_record)
    original = result.enrichments[0].original_value
    enriched = result.enrichments[0].enriched_value

    assert original["resourceTypeGeneral"] == "Text"
    assert enriched["resourceTypeGeneral"] == "JournalArticle"


def test_fallback_when_no_types_in_index():
    """Falls back to minimal types object when index has no types field."""
    index = MagicMock()
    index.has_doi.return_value = True
    index.get_field.return_value = None
    transformer = ResourceTypeTransformer(_make_config(), index)

    input_record = {
        "doi": "10.1234/test",
        "resourceTypeGeneral": "Text",
        "inferredResourceTypeGeneral": "JournalArticle",
    }

    result = transformer.transform(input_record)
    assert not result.skipped

    original = result.enrichments[0].original_value
    enriched = result.enrichments[0].enriched_value
    assert original == {"resourceTypeGeneral": "Text"}
    assert enriched == {"resourceTypeGeneral": "JournalArticle"}
