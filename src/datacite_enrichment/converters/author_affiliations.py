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
        records_index: Any,  # RecordsSQLiteIndex or similar
        logger: Optional[logging.Logger] = None,
    ):
        super().__init__(config, records_index, logger)

        self._name_matching_config = self._get_name_matching_config()
        self._match_log: List[Dict[str, Any]] = []

    def _get_name_matching_config(self) -> MatcherConfig:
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
            existing_affiliations = original_creator.get("affiliation", [])

            enriched_affiliations, has_new_match = self._build_enriched_affiliation_list(
                existing_affiliations, affiliations
            )

            if not has_new_match:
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

    def _build_enriched_affiliation_list(
        self,
        existing_affiliations: List[Dict[str, Any]],
        predictions: List[Dict[str, Any]],
    ) -> tuple:
        """Build unified affiliation list preserving existing, enriching matched.

        Mirrors build_enrichment_records / build_person_value from the Rust repo.

        Returns:
            (enriched_affiliations, has_new_match) tuple.
        """
        pred_lookup = {}
        for pred in predictions:
            aff_text = pred.get("affiliation", "")
            if aff_text:
                pred_lookup[aff_text.strip().lower()] = pred

        enriched = []
        has_new_match = False
        matched_pred_keys = set()

        for existing_aff in existing_affiliations:
            existing_name = existing_aff.get("name", "").strip().lower()
            had_existing_ror = (
                existing_aff.get("affiliationIdentifierScheme") == "ROR"
            )

            matching_pred = pred_lookup.get(existing_name)

            if matching_pred:
                matched_pred_keys.add(existing_name)
                new_ror_id = matching_pred.get("ror_id")

                if new_ror_id and not had_existing_ror:
                    has_new_match = True
                    enriched.append({
                        "name": existing_aff.get("name", matching_pred.get("affiliation", "")),
                        "affiliationIdentifier": new_ror_id,
                        "affiliationIdentifierScheme": "ROR",
                        "schemeUri": "https://ror.org",
                    })
                else:
                    enriched.append(existing_aff)
            else:
                enriched.append(existing_aff)

        for pred in predictions:
            aff_text = pred.get("affiliation", "")
            if not aff_text:
                continue
            normalized = aff_text.strip().lower()
            if normalized in matched_pred_keys:
                continue

            ror_id = pred.get("ror_id")
            if ror_id:
                has_new_match = True
                enriched.append({
                    "name": aff_text,
                    "affiliationIdentifier": ror_id,
                    "affiliationIdentifierScheme": "ROR",
                    "schemeUri": "https://ror.org",
                })
            else:
                enriched.append({"name": aff_text})

        return enriched, has_new_match

    def _log_match(self, doi: str, match_result: MatchResult) -> None:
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
        return self._match_log

    def export_match_log(self, filepath: str) -> int:
        with open(filepath, "w") as f:
            for entry in self._match_log:
                f.write(json.dumps(entry) + "\n")
        return len(self._match_log)

    def clear_match_log(self) -> None:
        self._match_log = []
