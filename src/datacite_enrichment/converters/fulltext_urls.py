# src/datacite_enrichment/converters/fulltext_urls.py
"""Transformer for full-text URL extraction results."""

import logging
from typing import Any, Dict, List, Optional

from ..config import TransformerConfig
from ..core.records.indexing import RecordsIndex
from .base import BaseTransformer, TransformResult


class FulltextUrlsTransformer(BaseTransformer):
    """Transformer for full-text URL extraction intermediate format.

    Converts the intermediate JSONL format from extract-urls command
    into relatedIdentifiers enrichments with References relation type.

    Expected input format:
    {
        "arxiv_id": "2308.11197",
        "doi": "10.48550/arxiv.2308.11197",
        "urls": [
            {"url": "https://github.com/user/repo", "type": "github"},
            {"url": "https://pypi.org/project/pkg", "type": "pypi"}
        ]
    }
    """

    def __init__(
        self,
        config: TransformerConfig,
        records_index: RecordsIndex,
        logger: Optional[logging.Logger] = None,
    ):
        """Initialize the transformer.

        Args:
            config: Transformer configuration.
            records_index: Index of existing DataCite records.
            logger: Optional logger instance.
        """
        super().__init__(config, records_index, logger)

    def transform(self, input_record: Dict[str, Any]) -> TransformResult:
        """Transform URL extraction record to enrichments.

        Args:
            input_record: Record with doi and urls array.

        Returns:
            TransformResult with insert_child enrichments for each URL.
        """
        doi = self.derive_doi(input_record)
        if not doi:
            return TransformResult.skip("no_doi")

        if not self.records_index.has_doi(doi):
            return TransformResult.skip("no_record")

        urls = input_record.get("urls", [])
        if not urls:
            return TransformResult.skip("no_match")

        existing = self.records_index.get_related_identifiers(doi) or []
        existing_urls = {
            ri.get("relatedIdentifier", "").lower()
            for ri in existing
            if ri.get("relatedIdentifierType") == "URL"
        }

        enrichments = []
        for url_info in urls:
            url = url_info.get("url", "")
            if not url:
                continue

            if url.lower() in existing_urls:
                continue

            enriched_value = {
                "relatedIdentifier": url,
                "relatedIdentifierType": "URL",
                "relationType": "References",
            }

            enrichment = self.builder.create_insert_child(
                doi=doi,
                field="relatedIdentifiers",
                enriched_value=enriched_value,
            )
            enrichments.append(enrichment)

            existing_urls.add(url.lower())

        if not enrichments:
            return TransformResult.skip("duplicate")

        return TransformResult.success(enrichments)
