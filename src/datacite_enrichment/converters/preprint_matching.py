"""Transformer for preprint matching results."""

import logging
from typing import Any, Dict, Optional

from ..config import TransformerConfig
from ..core.records.indexing import RecordsIndex
from .base import BaseTransformer, TransformResult


class PreprintMatchingTransformer(BaseTransformer):
    """Transformer for preprint matching results.

    Converts preprint-to-published DOI matches into relatedIdentifiers
    enrichments with IsVersionOf relation type.

    Expected input format:
    {
        "input_doi": "10.48550/arxiv.2302.11569",
        "matched_doi": "10.3390/app12147188",
        "confidence": 0.8345
    }
    """

    def __init__(
        self,
        config: TransformerConfig,
        records_index: RecordsIndex,
        logger: Optional[logging.Logger] = None,
    ):
        """Initialize the preprint matching transformer.

        Args:
            config: Transformer configuration.
            records_index: Index of existing DataCite records.
            logger: Optional logger instance.
        """
        super().__init__(config, records_index, logger)
        self.confidence_threshold = self._get_confidence_threshold()

    def _get_confidence_threshold(self) -> float:
        """Extract confidence threshold from config filters.

        Returns:
            Confidence threshold value (default 0.0).
        """
        for mapping in self.config.mapping:
            for filter_conf in mapping.filters:
                if hasattr(filter_conf, 'type') and filter_conf.type == "confidence_threshold":
                    return filter_conf.min_value or 0.0
                elif isinstance(filter_conf, dict) and filter_conf.get("type") == "confidence_threshold":
                    return filter_conf.get("min_value", 0.0)
        return 0.0

    def transform(self, input_record: Dict[str, Any]) -> TransformResult:
        """Transform preprint matching record to enrichment.

        Args:
            input_record: Preprint matching record with input_doi,
                matched_doi, and confidence fields.

        Returns:
            TransformResult with insert_child enrichment for relatedIdentifiers.
        """
        doi = self.derive_doi(input_record)
        if not doi:
            return TransformResult.skip("no_doi")

        confidence = input_record.get("confidence", 0.0)
        if confidence < self.confidence_threshold:
            return TransformResult.skip("filter")

        if not self.records_index.has_doi(doi):
            return TransformResult.skip("no_record")

        matched_doi = input_record.get("matched_doi", "")
        if not matched_doi:
            return TransformResult.skip("no_match")

        if self.records_index.has_relation_type(doi, "IsVersionOf", "DOI"):
            return TransformResult.skip("existing_relation")

        enriched_value = {
            "relatedIdentifier": matched_doi,
            "relatedIdentifierType": "DOI",
            "relationType": "IsVersionOf",
        }

        enrichment = self.builder.create_insert_child(
            doi=doi,
            field="relatedIdentifiers",
            enriched_value=enriched_value,
        )

        return TransformResult.success([enrichment])
