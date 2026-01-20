"""Transformer for author affiliation enrichments."""

import copy
import json
import logging
from typing import Any, Dict, List, Optional

from ..config import TransformerConfig
from ..core.names.matching import (
    CreatorMatcher,
    MatchResult,
    MatchStrategy,
    NameMatchingConfig as MatcherConfig,
)
from ..core.records.indexing import RecordsIndex
from .base import BaseTransformer, TransformResult


class AuthorAffiliationsTransformer(BaseTransformer):
    """Transformer for author affiliation enrichments.

    Converts author affiliation predictions into creator update_child
    enrichments with affiliation details and ROR identifiers.

    Expected input format:
    {
        "arxiv_id": "arXiv:0704.0047",
        "prediction": [
            {
                "name": "Tadej Kosel",
                "affiliations": [
                    {
                        "affiliation": "Faculty of Mechanical Engineering...",
                        "ror_id": "https://ror.org/05njb9z20"
                    }
                ]
            }
        ]
    }
    """

    def __init__(
        self,
        config: TransformerConfig,
        records_index: RecordsIndex,
        logger: Optional[logging.Logger] = None,
    ):
        """Initialize the author affiliations transformer.

        Args:
            config: Transformer configuration.
            records_index: Index of existing DataCite records.
            logger: Optional logger instance.
        """
        super().__init__(config, records_index, logger)

        self._name_matching_config = self._get_name_matching_config()
        self._match_log: List[Dict[str, Any]] = []

    def _get_name_matching_config(self) -> MatcherConfig:
        """Get name matching configuration from transformer config.

        Returns:
            MatcherConfig with appropriate settings.
        """
        if self.config.creator_matching and self.config.creator_matching.name_matching:
            nm = self.config.creator_matching.name_matching
            return MatcherConfig(
                strategy=nm.strategy,
                fuzzy_threshold=nm.fuzzy_threshold,
                initial_matching=nm.initial_matching,
                allow_partial_given=nm.allow_partial_given,
                require_family_match=nm.require_family_match,
                min_family_similarity=nm.min_family_similarity,
                log_match_details=nm.log_match_details,
            )
        return MatcherConfig()

    def transform(self, input_record: Dict[str, Any]) -> TransformResult:
        """Transform author affiliation record to enrichments.

        Args:
            input_record: Author affiliation record with arxiv_id
                and prediction array.

        Returns:
            TransformResult with update_child enrichments for creators.
        """
        doi = self.derive_doi(input_record)
        if not doi:
            return TransformResult.skip("no_doi")

        if not self.records_index.has_doi(doi):
            return TransformResult.skip("no_record")

        existing_creators = self.records_index.get_creators(doi)
        if not existing_creators:
            return TransformResult(
                skipped=True,
                skip_reason="no_creators",
                warnings=[f"DOI {doi} has no creators to match against"]
            )

        matcher = CreatorMatcher(existing_creators, self._name_matching_config)

        enrichments = []
        warnings = []

        skipped_empty_name = 0
        skipped_empty_affiliations = 0
        skipped_empty_affiliation_text = 0

        predictions = input_record.get("prediction", [])
        for pred in predictions:
            name = pred.get("name", "")
            affiliations = pred.get("affiliations", [])

            if not name:
                skipped_empty_name += 1
                continue

            if not affiliations:
                skipped_empty_affiliations += 1
                continue

            match_result = matcher.find_match_fuzzy(name)

            if not match_result.matched:
                warnings.append(
                    f"DOI {doi}: Could not match author '{name}' to existing creators"
                )
                continue

            if (self._name_matching_config.log_match_details and
                    match_result.strategy != MatchStrategy.EXACT):
                self._log_match(doi, match_result)

            original_creator = matcher.get_creator(match_result.creator_index)

            enriched_affiliations = self._build_affiliations(affiliations)

            if not enriched_affiliations:
                skipped_empty_affiliation_text += 1
                continue

            enriched_creator = copy.deepcopy(original_creator)
            enriched_creator["affiliation"] = enriched_affiliations

            enrichment = self.builder.create_update_child(
                doi=doi,
                field="creators",
                original_value=original_creator,
                enriched_value=enriched_creator,
            )
            enrichments.append(enrichment)

        if not enrichments and not warnings:
            total_predictions = len(predictions)
            if total_predictions == 0:
                return TransformResult(
                    skipped=True,
                    skip_reason="no_predictions",
                    warnings=[f"DOI {doi} has no predictions in input"]
                )
            elif skipped_empty_name == total_predictions:
                return TransformResult(
                    skipped=True,
                    skip_reason="empty_names",
                    warnings=[f"DOI {doi}: All {total_predictions} predictions have empty author names"]
                )
            elif skipped_empty_affiliations == total_predictions:
                return TransformResult(
                    skipped=True,
                    skip_reason="empty_affiliations",
                    warnings=[f"DOI {doi}: All {total_predictions} predictions have empty affiliation lists"]
                )
            elif skipped_empty_affiliation_text > 0:
                return TransformResult(
                    skipped=True,
                    skip_reason="empty_affiliation_text",
                    warnings=[f"DOI {doi}: All matched authors have empty affiliation text"]
                )
            else:
                return TransformResult.skip("no_match")

        return TransformResult.success(enrichments, warnings)

    def _build_affiliations(
        self,
        affiliations: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Build DataCite-compliant affiliation objects.

        Args:
            affiliations: List of affiliation dicts from enrichment source.

        Returns:
            List of DataCite affiliation objects.
        """
        result = []

        for aff in affiliations:
            aff_text = aff.get("affiliation", "")
            if not aff_text:
                continue

            enriched_aff = {"name": aff_text}

            ror_id = aff.get("ror_id")
            if ror_id:
                enriched_aff["affiliationIdentifier"] = ror_id
                enriched_aff["affiliationIdentifierScheme"] = "ROR"
                enriched_aff["schemeUri"] = "https://ror.org"

            result.append(enriched_aff)

        return result

    def _log_match(self, doi: str, match_result: MatchResult) -> None:
        """Log details of a fuzzy match for review.

        Args:
            doi: DOI of the record.
            match_result: Match result with details.
        """
        log_entry = {
            "doi": doi,
            "enrichment_name": match_result.query_name,
            "matched_creator": match_result.matched_name,
            "match_strategy": match_result.strategy.value,
            "confidence": round(match_result.confidence, 3),
            "family_similarity": round(match_result.family_similarity, 3),
            "given_match_type": match_result.given_match_type,
        }
        self._match_log.append(log_entry)

        self.logger.debug(
            f"Fuzzy match: '{match_result.query_name}' -> '{match_result.matched_name}' "
            f"[{match_result.strategy.value}, conf={match_result.confidence:.2f}]"
        )

    def get_match_log(self) -> List[Dict[str, Any]]:
        """Get all logged fuzzy matches.

        Returns:
            List of match log entries.
        """
        return self._match_log

    def export_match_log(self, filepath: str) -> int:
        """Export match log to a JSONL file.

        Args:
            filepath: Path to output file.

        Returns:
            Number of entries written.
        """
        with open(filepath, "w") as f:
            for entry in self._match_log:
                f.write(json.dumps(entry) + "\n")
        return len(self._match_log)

    def clear_match_log(self) -> None:
        """Clear the match log."""
        self._match_log = []
