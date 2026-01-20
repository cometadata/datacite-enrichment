# tests/test_merge_actions.py
"""Tests for merge action handlers."""

import pytest

from datacite_enrichment.merging import MergeActionHandler
from datacite_enrichment.merging.actions import _find_matching_related_identifier


class TestRelatedIdentifierMatching:
    """Test related identifier matching logic."""

    def test_match_by_identifier_and_type(self):
        """Match requires both identifier and type."""
        array = [
            {"relatedIdentifier": "https://github.com/user/repo", "relationType": "IsSourceOf"}
        ]
        target = {"relatedIdentifier": "https://github.com/user/repo", "relationType": "IsSourceOf"}

        result = _find_matching_related_identifier(array, target)
        assert result == 0

    def test_no_match_different_type(self):
        """Different relation types don't match by default."""
        array = [
            {"relatedIdentifier": "https://github.com/user/repo", "relationType": "IsSourceOf"}
        ]
        target = {"relatedIdentifier": "https://github.com/user/repo", "relationType": "References"}

        result = _find_matching_related_identifier(array, target)
        assert result is None

    def test_match_ignore_relation_type(self):
        """Can match ignoring relation type."""
        array = [
            {"relatedIdentifier": "https://github.com/user/repo", "relationType": "IsSourceOf"}
        ]
        target = {"relatedIdentifier": "https://github.com/user/repo", "relationType": "References"}

        result = _find_matching_related_identifier(array, target, ignore_relation_type=True)
        assert result == 0


class TestUrlDeduplication:
    """Test URL deduplication during insert_child."""

    @pytest.fixture
    def base_record(self):
        """Create base record with existing related identifiers."""
        return {
            "id": "10.1234/test",
            "attributes": {
                "doi": "10.1234/test",
                "relatedIdentifiers": [
                    {
                        "relatedIdentifier": "https://github.com/user/repo",
                        "relatedIdentifierType": "URL",
                        "relationType": "IsSourceOf"
                    }
                ]
            }
        }

    def test_duplicate_exact_match_skipped(self, base_record):
        """Exact duplicate (same URL and relation type) is skipped."""
        new_value = {
            "relatedIdentifier": "https://github.com/user/repo",
            "relatedIdentifierType": "URL",
            "relationType": "IsSourceOf"
        }

        result, was_modified, reason = MergeActionHandler.apply_insert_child(
            base_record, "relatedIdentifiers", new_value
        )

        assert not was_modified
        assert reason == "duplicate"
        assert len(result["attributes"]["relatedIdentifiers"]) == 1

    def test_url_with_references_updates_existing(self, base_record):
        """Software repo URL (References) replaces existing with different type."""
        new_value = {
            "relatedIdentifier": "https://github.com/user/repo",
            "relatedIdentifierType": "URL",
            "relationType": "References"  # Software repo type
        }

        result, was_modified, reason = MergeActionHandler.apply_insert_child(
            base_record, "relatedIdentifiers", new_value
        )

        assert was_modified
        assert reason == "updated_relation_type"
        assert len(result["attributes"]["relatedIdentifiers"]) == 1
        # Verify it was updated to References
        assert result["attributes"]["relatedIdentifiers"][0]["relationType"] == "References"

    def test_non_references_skipped_when_url_exists(self, base_record):
        """Non-References type skipped when same URL already exists."""
        new_value = {
            "relatedIdentifier": "https://github.com/user/repo",
            "relatedIdentifierType": "URL",
            "relationType": "IsDescribedBy"  # Different non-References type
        }

        result, was_modified, reason = MergeActionHandler.apply_insert_child(
            base_record, "relatedIdentifiers", new_value
        )

        assert not was_modified
        assert reason == "duplicate_url"
        assert len(result["attributes"]["relatedIdentifiers"]) == 1
        # Original type preserved
        assert result["attributes"]["relatedIdentifiers"][0]["relationType"] == "IsSourceOf"

    def test_new_url_inserted(self, base_record):
        """New URL is inserted normally."""
        new_value = {
            "relatedIdentifier": "https://github.com/other/project",
            "relatedIdentifierType": "URL",
            "relationType": "References"
        }

        result, was_modified, reason = MergeActionHandler.apply_insert_child(
            base_record, "relatedIdentifiers", new_value
        )

        assert was_modified
        assert reason == "inserted"
        assert len(result["attributes"]["relatedIdentifiers"]) == 2

    def test_references_not_overwritten(self):
        """Existing References type is not overwritten by other types."""
        record = {
            "id": "10.1234/test",
            "attributes": {
                "doi": "10.1234/test",
                "relatedIdentifiers": [
                    {
                        "relatedIdentifier": "https://github.com/user/repo",
                        "relatedIdentifierType": "URL",
                        "relationType": "References"  # Already a software repo reference
                    }
                ]
            }
        }

        new_value = {
            "relatedIdentifier": "https://github.com/user/repo",
            "relatedIdentifierType": "URL",
            "relationType": "IsSourceOf" 
        }

        result, was_modified, reason = MergeActionHandler.apply_insert_child(
            record, "relatedIdentifiers", new_value
        )

        assert not was_modified
        assert reason == "duplicate_url"
        assert result["attributes"]["relatedIdentifiers"][0]["relationType"] == "References"

    def test_references_to_references_is_duplicate(self):
        """Adding References when References already exists is a duplicate."""
        record = {
            "id": "10.1234/test",
            "attributes": {
                "doi": "10.1234/test",
                "relatedIdentifiers": [
                    {
                        "relatedIdentifier": "https://github.com/user/repo",
                        "relatedIdentifierType": "URL",
                        "relationType": "References"
                    }
                ]
            }
        }

        new_value = {
            "relatedIdentifier": "https://github.com/user/repo",
            "relatedIdentifierType": "URL",
            "relationType": "References"
        }

        result, was_modified, reason = MergeActionHandler.apply_insert_child(
            record, "relatedIdentifiers", new_value
        )

        assert not was_modified
        assert reason == "duplicate"
