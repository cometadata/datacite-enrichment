"""Transformer for resourceTypeGeneral reclassifications."""

import copy
import logging
from typing import Any, Dict, Optional

from ..config import TransformerConfig
from .base import BaseTransformer, TransformResult


class ResourceTypeTransformer(BaseTransformer):
    """Transformer for resourceTypeGeneral reclassifications.

    Updates resourceTypeGeneral field based on inferred classifications.

    Expected input format:
    {
        "doi": "10.5281/zenodo.15414",
        "resourceType": "Journal article",
        "resourceTypeGeneral": "Text",
        "inferredResourceTypeGeneral": "JournalArticle"
    }
    """

    def __init__(
        self,
        config: TransformerConfig,
        records_index: Any,  # RecordsSQLiteIndex or similar
        logger: Optional[logging.Logger] = None,
    ):
        super().__init__(config, records_index, logger)

    def transform(self, input_record: Dict[str, Any]) -> TransformResult:
        doi = self.derive_doi(input_record)
        if not doi:
            return TransformResult.skip("no_doi")

        if not self.records_index.has_doi(doi):
            return TransformResult.skip("no_record")

        inferred_type = input_record.get("inferredResourceTypeGeneral")
        if not inferred_type:
            return TransformResult.skip("no_match")

        current_type = input_record.get("resourceTypeGeneral")

        if current_type == inferred_type:
            return TransformResult.skip("no_change")

        original_types = self.records_index.get_field(doi, "types")
        if not original_types:
            original_types = {"resourceTypeGeneral": current_type}

        enriched_types = copy.deepcopy(original_types)
        enriched_types["resourceTypeGeneral"] = inferred_type

        enrichment = self.builder.create_update(
            doi=doi,
            field="types",
            original_value=original_types,
            enriched_value=enriched_types,
        )

        return TransformResult.success([enrichment])
