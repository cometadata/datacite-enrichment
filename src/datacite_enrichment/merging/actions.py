"""Action-specific merge implementations for enrichment application."""

import logging
from typing import Any, Dict, List, Optional, Tuple

from ..core.records.indexing import ParsedEnrichment
from ..core.names.matching import CreatorMatcher, NameMatchingConfig
from ..core.identifiers.doi import normalize_doi

logger = logging.getLogger(__name__)


def find_matching_child(
    array: List[Dict[str, Any]],
    target: Dict[str, Any],
    field: str,
    creators_matcher: Optional[CreatorMatcher] = None
) -> Optional[int]:
    """Find index of matching item in array.

    Uses field-specific matching logic:
    - creators: match on familyName + givenName or name (with fuzzy matching)
    - relatedIdentifiers: match on relatedIdentifier + relationType
    - fundingReferences: match on funderIdentifier or funderName
    - contributors: match on name + contributorType
    - other: exact match on all keys

    Args:
        array: Array of items to search.
        target: Target item to match.
        field: Field name to determine matching strategy.
        creators_matcher: Optional pre-built CreatorMatcher for creator matching.

    Returns:
        Index of matching item, or None if not found.
    """
    if not array or not target:
        return None

    if field == "creators":
        return _find_matching_creator(array, target, creators_matcher)
    elif field == "relatedIdentifiers":
        return _find_matching_related_identifier(array, target)
    elif field == "fundingReferences":
        return _find_matching_funding_reference(array, target)
    elif field == "contributors":
        return _find_matching_contributor(array, target)
    else:
        return _find_matching_generic(array, target)


def _find_matching_creator(
    array: List[Dict[str, Any]],
    target: Dict[str, Any],
    creators_matcher: Optional[CreatorMatcher] = None
) -> Optional[int]:
    """Find matching creator in array.

    Args:
        array: List of creators.
        target: Creator to find.
        creators_matcher: Optional pre-built CreatorMatcher.

    Returns:
        Index of matching creator, or None.
    """
    target_name = target.get("name", "")
    target_given = target.get("givenName", "")
    target_family = target.get("familyName", "")

    if target_name:
        search_name = target_name
    elif target_given and target_family:
        search_name = f"{target_given} {target_family}"
    else:
        return None

    if creators_matcher is None:
        creators_matcher = CreatorMatcher(array)

    return creators_matcher.find_match(search_name)


def _find_matching_related_identifier(
    array: List[Dict[str, Any]],
    target: Dict[str, Any],
    ignore_relation_type: bool = False
) -> Optional[int]:
    """Find matching related identifier in array.

    Matches on normalized relatedIdentifier and optionally relationType.

    Args:
        array: List of related identifiers.
        target: Related identifier to find.
        ignore_relation_type: If True, match only on relatedIdentifier (ignoring relationType).

    Returns:
        Index of matching item, or None.
    """
    target_id = normalize_doi(target.get("relatedIdentifier", ""))
    target_type = target.get("relationType", "")

    for i, item in enumerate(array):
        item_id = normalize_doi(item.get("relatedIdentifier", ""))
        item_type = item.get("relationType", "")

        if ignore_relation_type:
            if item_id == target_id:
                return i
        else:
            if item_id == target_id and item_type == target_type:
                return i

    return None


def _find_matching_funding_reference(
    array: List[Dict[str, Any]],
    target: Dict[str, Any]
) -> Optional[int]:
    """Find matching funding reference in array.

    Matches on funderIdentifier or funderName + awardNumber.

    Args:
        array: List of funding references.
        target: Funding reference to find.

    Returns:
        Index of matching item, or None.
    """
    target_funder_id = target.get("funderIdentifier", "")
    target_funder_name = target.get("funderName", "")
    target_award = target.get("awardNumber", "")

    for i, item in enumerate(array):
        item_funder_id = item.get("funderIdentifier", "")
        item_funder_name = item.get("funderName", "")
        item_award = item.get("awardNumber", "")

        if target_funder_id and item_funder_id:
            if target_funder_id == item_funder_id:
                if not target_award or target_award == item_award:
                    return i
        elif target_funder_name and item_funder_name:
            if target_funder_name.lower() == item_funder_name.lower():
                if not target_award or target_award == item_award:
                    return i

    return None


def _find_matching_contributor(
    array: List[Dict[str, Any]],
    target: Dict[str, Any]
) -> Optional[int]:
    """Find matching contributor in array.

    Matches on name and contributorType.

    Args:
        array: List of contributors.
        target: Contributor to find.

    Returns:
        Index of matching item, or None.
    """
    target_name = target.get("name", "").lower()
    target_type = target.get("contributorType", "")

    for i, item in enumerate(array):
        item_name = item.get("name", "").lower()
        item_type = item.get("contributorType", "")

        if item_name == target_name and item_type == target_type:
            return i

    return None


def _find_matching_generic(
    array: List[Dict[str, Any]],
    target: Dict[str, Any]
) -> Optional[int]:
    """Find matching item using generic key comparison.

    Matches if target is a subset of an item in the array.

    Args:
        array: List of items.
        target: Item to find.

    Returns:
        Index of matching item, or None.
    """
    for i, item in enumerate(array):
        if _is_subset_match(target, item):
            return i
    return None


def _is_subset_match(target: Dict[str, Any], item: Dict[str, Any]) -> bool:
    """Check if target values are a subset of item values.

    Args:
        target: Target dictionary.
        item: Item to compare against.

    Returns:
        True if all target key-values exist in item.
    """
    for key, value in target.items():
        if key not in item:
            return False
        if item[key] != value:
            return False
    return True


class MergeActionHandler:
    """Handles application of enrichments to records."""

    @staticmethod
    def apply_insert_child(
        record: Dict[str, Any],
        field: str,
        enriched_value: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], bool, str]:
        """Append enriched_value to array field.

        For relatedIdentifiers URLs, handles deduplication by preferring
        "References" relationType (software repo URLs) over other types.

        Args:
            record: Record to modify.
            field: Array field to insert into.
            enriched_value: Value to insert.

        Returns:
            Tuple of (modified_record, was_modified, reason).
        """
        attributes = record.get("attributes", {})
        array = attributes.get(field, [])

        existing_index = find_matching_child(array, enriched_value, field)
        if existing_index is not None:
            return record, False, "duplicate"

        # Special handling for relatedIdentifiers URLs:
        # If same URL exists with different relationType, prefer "References" (software repo)
        if field == "relatedIdentifiers":
            url_match_index = _find_matching_related_identifier(
                array, enriched_value, ignore_relation_type=True
            )
            if url_match_index is not None:
                existing_item = array[url_match_index]
                new_type = enriched_value.get("relationType", "")
                existing_type = existing_item.get("relationType", "")

                # If new is "References" (software repo), update existing
                if new_type == "References" and existing_type != "References":
                    array = list(array)
                    array[url_match_index] = enriched_value
                    attributes[field] = array
                    record["attributes"] = attributes
                    logger.debug(
                        f"Updated relatedIdentifier from {existing_type} to References: "
                        f"{enriched_value.get('relatedIdentifier', '')}"
                    )
                    return record, True, "updated_relation_type"

                # Otherwise, skip (keep existing, which is either References or same type)
                return record, False, "duplicate_url"

        array = list(array)
        array.append(enriched_value)
        attributes[field] = array
        record["attributes"] = attributes

        return record, True, "inserted"

    @staticmethod
    def apply_update_child(
        record: Dict[str, Any],
        field: str,
        original_value: Dict[str, Any],
        enriched_value: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], bool, str]:
        """Find matching item in array and update it.

        Args:
            record: Record to modify.
            field: Array field to update within.
            original_value: Original item to find.
            enriched_value: Updated item to replace with.

        Returns:
            Tuple of (modified_record, was_modified, reason).
        """
        attributes = record.get("attributes", {})
        array = attributes.get(field, [])

        if not array:
            return record, False, "empty_array"

        creators_matcher = None
        if field == "creators":
            creators_matcher = CreatorMatcher(array)

        index = find_matching_child(array, original_value, field, creators_matcher)

        if index is None:
            return record, False, "not_found"

        array = list(array)
        array[index] = enriched_value
        attributes[field] = array
        record["attributes"] = attributes

        return record, True, "updated"

    @staticmethod
    def apply_update(
        record: Dict[str, Any],
        field: str,
        enriched_value: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], bool, str]:
        """Replace entire field with enriched_value.

        Args:
            record: Record to modify.
            field: Field to replace.
            enriched_value: New value for field.

        Returns:
            Tuple of (modified_record, was_modified, reason).
        """
        attributes = record.get("attributes", {})
        attributes[field] = enriched_value
        record["attributes"] = attributes

        return record, True, "replaced"

    @staticmethod
    def apply_delete_child(
        record: Dict[str, Any],
        field: str,
        original_value: Dict[str, Any]
    ) -> Tuple[Dict[str, Any], bool, str]:
        """Remove matching item from array field.

        Args:
            record: Record to modify.
            field: Array field to delete from.
            original_value: Item to delete.

        Returns:
            Tuple of (modified_record, was_modified, reason).
        """
        attributes = record.get("attributes", {})
        array = attributes.get(field, [])

        if not array:
            return record, False, "empty_array"

        creators_matcher = None
        if field == "creators":
            creators_matcher = CreatorMatcher(array)

        index = find_matching_child(array, original_value, field, creators_matcher)

        if index is None:
            return record, False, "not_found"

        array = list(array)
        array.pop(index)
        attributes[field] = array
        record["attributes"] = attributes

        return record, True, "deleted"

    @staticmethod
    def apply_enrichment(
        record: Dict[str, Any],
        enrichment: ParsedEnrichment
    ) -> Tuple[Dict[str, Any], bool, str]:
        """Route to appropriate action handler.

        Args:
            record: Record to modify.
            enrichment: Enrichment to apply.

        Returns:
            Tuple of (modified_record, was_modified, reason).
        """
        action = enrichment.action
        field = enrichment.field
        original_value = enrichment.original_value or {}
        enriched_value = enrichment.enriched_value or {}

        if action == "insert_child":
            return MergeActionHandler.apply_insert_child(
                record, field, enriched_value
            )
        elif action == "update_child":
            return MergeActionHandler.apply_update_child(
                record, field, original_value, enriched_value
            )
        elif action == "update":
            return MergeActionHandler.apply_update(
                record, field, enriched_value
            )
        elif action == "delete_child":
            return MergeActionHandler.apply_delete_child(
                record, field, original_value
            )
        else:
            logger.warning(f"Unknown action: {action}")
            return record, False, f"unknown_action:{action}"
