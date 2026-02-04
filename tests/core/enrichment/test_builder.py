"""Tests for EnrichmentBuilder."""

import pytest

from datacite_enrichment.core.enrichment.builder import EnrichmentBuilder
from datacite_enrichment.core.enrichment.record import Source, ProcessResource


@pytest.fixture
def builder():
    """Create a builder with test sources and resources."""
    sources = [Source(name="Test Source", contributor_type="Producer")]
    resources = [ProcessResource(
        related_identifier="10.1234/process",
        related_identifier_type="DOI",
        relation_type="IsDescribedBy",
    )]
    return EnrichmentBuilder(contributors=sources, resources=resources)


class TestEnrichmentBuilder:
    """Tests for EnrichmentBuilder methods."""

    def test_create_insert(self, builder):
        """create_insert creates enrichment with insert action."""
        enrichment = builder.create_insert(
            doi="10.1234/test",
            field="relatedIdentifiers",
            enriched_value={"relatedIdentifier": "10.5678/other"},
        )
        assert enrichment.doi == "10.1234/test"
        assert enrichment.action == "insert"
        assert enrichment.field == "relatedIdentifiers"
        assert enrichment.enriched_value == {"relatedIdentifier": "10.5678/other"}
        assert enrichment.original_value is None

    def test_create_update_child(self, builder):
        """create_update_child creates enrichment with updateChild action."""
        enrichment = builder.create_update_child(
            doi="10.1234/test",
            field="creators",
            original_value={"name": "John"},
            enriched_value={"name": "John", "affiliation": [{"name": "MIT"}]},
        )
        assert enrichment.action == "updateChild"
        assert enrichment.original_value == {"name": "John"}
        assert enrichment.enriched_value["affiliation"] == [{"name": "MIT"}]

    def test_create_update(self, builder):
        """create_update creates enrichment with update action."""
        enrichment = builder.create_update(
            doi="10.1234/test",
            field="publisher",
            original_value="Old Publisher",
            enriched_value="New Publisher",
        )
        assert enrichment.action == "update"
        assert enrichment.original_value == "Old Publisher"
        assert enrichment.enriched_value == "New Publisher"

    def test_create_delete_child(self, builder):
        """create_delete_child creates enrichment with deleteChild action."""
        enrichment = builder.create_delete_child(
            doi="10.1234/test",
            field="relatedIdentifiers",
            original_value={"relatedIdentifier": "10.5678/remove"},
        )
        assert enrichment.action == "deleteChild"
        assert enrichment.original_value == {"relatedIdentifier": "10.5678/remove"}
        assert enrichment.enriched_value is None

    def test_builder_attaches_contributors(self, builder):
        """Builder attaches contributors to all created enrichments."""
        enrichment = builder.create_insert(
            doi="10.1234/test",
            field="relatedIdentifiers",
            enriched_value={},
        )
        assert len(enrichment.contributors) == 1
        assert enrichment.contributors[0].name == "Test Source"

    def test_builder_attaches_resources(self, builder):
        """Builder attaches resources to all created enrichments."""
        enrichment = builder.create_insert(
            doi="10.1234/test",
            field="relatedIdentifiers",
            enriched_value={},
        )
        assert len(enrichment.resources) == 1
        assert enrichment.resources[0].related_identifier == "10.1234/process"

    def test_create_generic(self, builder):
        """create method works with any action."""
        enrichment = builder.create(
            doi="10.1234/test",
            action="insert",
            field="relatedIdentifiers",
            enriched_value={"test": "value"},
        )
        assert enrichment.action == "insert"
