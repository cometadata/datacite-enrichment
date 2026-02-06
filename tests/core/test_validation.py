"""Tests for enrichment validation."""

from datacite_enrichment.core.validation import (
    validate_enrichment,
    is_valid_enrichment,
)


class TestValidateEnrichment:
    """Tests for validate_enrichment function."""

    def test_valid_enrichment_passes(self):
        """Valid enrichment should pass validation."""
        enrichment = {
            "doi": "10.1234/test",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "insert",
            "enrichedValue": {"relatedIdentifier": "10.9999/other"},
        }
        # Should not raise
        validate_enrichment(enrichment)

    def test_missing_doi_fails(self):
        """Missing doi should fail validation."""
        enrichment = {
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "insert",
            "enrichedValue": {},
        }
        valid, error = is_valid_enrichment(enrichment)
        assert not valid
        assert "doi" in error.lower()

    def test_missing_contributors_fails(self):
        """Missing contributors should fail validation."""
        enrichment = {
            "doi": "10.1234/test",
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "insert",
            "enrichedValue": {},
        }
        valid, error = is_valid_enrichment(enrichment)
        assert not valid

    def test_invalid_action_fails(self):
        """Invalid action should fail validation."""
        enrichment = {
            "doi": "10.1234/test",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "invalid_action",
            "enrichedValue": {},
        }
        valid, error = is_valid_enrichment(enrichment)
        assert not valid

    def test_extra_fields_fail(self):
        """Extra fields should fail due to additionalProperties: false."""
        enrichment = {
            "doi": "10.1234/test",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "insert",
            "enrichedValue": {},
            "extraField": "should fail",
        }
        valid, error = is_valid_enrichment(enrichment)
        assert not valid

    def test_update_requires_original_value(self):
        """update action requires originalValue."""
        enrichment = {
            "doi": "10.1234/test",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "update",
            "enrichedValue": {},
            # missing originalValue
        }
        valid, error = is_valid_enrichment(enrichment)
        assert not valid

    def test_delete_child_requires_original_value(self):
        """deleteChild action requires originalValue."""
        enrichment = {
            "doi": "10.1234/test",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "deleteChild",
            # missing originalValue
        }
        valid, error = is_valid_enrichment(enrichment)
        assert not valid


class TestIsValidEnrichment:
    """Tests for is_valid_enrichment function."""

    def test_returns_tuple(self):
        """Should return (bool, Optional[str]) tuple."""
        enrichment = {
            "doi": "10.1234/test",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "insert",
            "enrichedValue": {},
        }
        result = is_valid_enrichment(enrichment)
        assert isinstance(result, tuple)
        assert len(result) == 2

    def test_valid_returns_true_none(self):
        """Valid enrichment returns (True, None)."""
        enrichment = {
            "doi": "10.1234/test",
            "contributors": [{"name": "Test", "contributorType": "Producer"}],
            "resources": [{
                "relatedIdentifier": "10.5678/resource",
                "relatedIdentifierType": "DOI",
                "relationType": "IsDescribedBy",
            }],
            "field": "relatedIdentifiers",
            "action": "insert",
            "enrichedValue": {},
        }
        valid, error = is_valid_enrichment(enrichment)
        assert valid is True
        assert error is None

    def test_invalid_returns_false_with_message(self):
        """Invalid enrichment returns (False, error_message)."""
        enrichment = {"invalid": "data"}
        valid, error = is_valid_enrichment(enrichment)
        assert valid is False
        assert error is not None
        assert isinstance(error, str)
