"""Main converter orchestrator for enrichment processing."""

import json
import logging
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Set, Type, Union

from .config import TransformerConfig, load_config
from .core.enrichment import EnrichmentRecord
from .core.records.indexing import RecordsIndex
from .core.validation import is_valid_enrichment
from .converters import (
    BaseTransformer,
    TransformStats,
    PreprintMatchingTransformer,
    AuthorAffiliationsTransformer,
    FulltextUrlsTransformer,
    ResourceTypeTransformer,
)
from .core.records.streaming import stream_json_array, stream_jsonl, extract_dois_from_input

logger = logging.getLogger(__name__)

# Registry of transformer types
TRANSFORMER_REGISTRY: Dict[str, Type[BaseTransformer]] = {
    "preprint_matching": PreprintMatchingTransformer,
    "author_affiliations": AuthorAffiliationsTransformer,
    "fulltext_urls": FulltextUrlsTransformer,
    "resource_type": ResourceTypeTransformer,
}


def get_transformer_class(config: TransformerConfig) -> Type[BaseTransformer]:
    """Get the appropriate transformer class for a configuration.

    Determines transformer type based on output field and mapping type:
    - array mapping type -> FulltextUrlsTransformer
    - relatedIdentifiers -> PreprintMatchingTransformer
    - creators -> AuthorAffiliationsTransformer

    Args:
        config: Transformer configuration.

    Returns:
        Transformer class to use.
    """
    output_field = config.output.field

    # Check for array mapping type (fulltext URLs pattern)
    for mapping in config.mapping:
        if hasattr(mapping, 'type') and mapping.type == "array":
            return FulltextUrlsTransformer

    if output_field == "relatedIdentifiers":
        return PreprintMatchingTransformer
    elif output_field == "creators":
        return AuthorAffiliationsTransformer
    elif output_field == "types":
        return ResourceTypeTransformer
    else:
        # Default to base class behavior through preprint matching
        return PreprintMatchingTransformer


class Converter:
    """Main converter for processing enrichment files.

    Handles loading configurations, building the records index,
    streaming input files, and writing enrichment output.
    """

    def __init__(
        self,
        records_path: Union[str, Path],
        log_level: str = "INFO",
    ):
        """Initialize the converter.

        Args:
            records_path: Path to records.jsonl.gz file.
            log_level: Logging level.
        """
        self.records_path = Path(records_path)
        self.records_index = RecordsIndex(self.records_path)
        self._index_built = False

        # Configure logging
        logging.basicConfig(
            level=getattr(logging, log_level.upper()),
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )

    def convert_file(
        self,
        input_path: Union[str, Path],
        config_path: Union[str, Path],
        output_path: Optional[Union[str, Path]] = None,
        skip_log_path: Optional[Union[str, Path]] = None,
        capture_skipped_input: bool = False,
    ) -> TransformStats:
        """Convert a single enrichment file.

        Args:
            input_path: Path to input enrichment file.
            config_path: Path to YAML configuration file.
            output_path: Path for output JSONL file (default: input_enrichments.jsonl).
            skip_log_path: Path for skip/warning log JSONL (default: input_skipped.jsonl).
            capture_skipped_input: If True, include full input data in skip log.

        Returns:
            TransformStats with conversion statistics.
        """
        input_path = Path(input_path)
        config_path = Path(config_path)

        if output_path is None:
            output_path = input_path.parent / f"{input_path.stem}_enrichments.jsonl"
        else:
            output_path = Path(output_path)

        if skip_log_path is None:
            skip_log_path = input_path.parent / f"{input_path.stem}_skipped.jsonl"
        else:
            skip_log_path = Path(skip_log_path)

        logger.info(f"Loading configuration from {config_path}")
        config = load_config(config_path)

        # Pass 1: Extract DOIs from input file
        logger.info(f"Extracting DOIs from {input_path}")
        doi_filter = extract_dois_from_input(input_path, config)
        logger.info(f"Found {len(doi_filter):,} unique DOIs in input")

        # Pass 2: Build filtered index
        if not self._index_built:
            logger.info(f"Building filtered index for {len(doi_filter):,} DOIs...")
            count = self.records_index.build_index(doi_filter=doi_filter)
            logger.info(f"Index built with {count:,} records")
            self._index_built = True

        transformer_class = get_transformer_class(config)
        transformer = transformer_class(config, self.records_index)

        input_format = config.input.format
        if input_format == "json_array":
            input_stream = stream_json_array(input_path)
        else:
            input_stream = stream_jsonl(input_path)

        logger.info(f"Processing {input_path}")
        logger.info(f"Output: {output_path}")

        count = 0
        validation_errors = 0
        with open(output_path, "w", encoding="utf-8") as f:
            for enrichment in transformer.process_stream(
                input_stream,
                capture_skipped_input=capture_skipped_input
            ):
                enrichment_dict = enrichment.to_dict()
                valid, error = is_valid_enrichment(enrichment_dict)
                if not valid:
                    validation_errors += 1
                    logger.warning(f"Invalid enrichment for DOI {enrichment.doi}: {error}")
                    transformer.stats.record_skip(
                        reason="validation_failed",
                        doi=enrichment.doi,
                        details=error,
                    )
                    continue
                f.write(json.dumps(enrichment_dict, ensure_ascii=False) + "\n")
                count += 1

        if validation_errors > 0:
            logger.warning(f"Skipped {validation_errors} invalid enrichments")

        stats = transformer.get_stats()
        logger.info(f"Conversion complete: {stats.summary()}")
        logger.info(f"Output written to {output_path}")

        if stats.skip_log or stats.warning_log:
            self._write_skip_log(stats, skip_log_path)
            logger.info(f"Skip log written to {skip_log_path}")

        return stats

    def _write_skip_log(
        self,
        stats: TransformStats,
        skip_log_path: Path
    ) -> None:
        """Write skip and warning logs to JSONL file.

        Args:
            stats: TransformStats containing skip/warning logs.
            skip_log_path: Path to write the log file.
        """
        with open(skip_log_path, "w", encoding="utf-8") as f:
            # Write skipped records
            for skip_record in stats.skip_log:
                record = skip_record.to_dict()
                record["type"] = "skip"
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

            # Write warnings (unmatched authors, etc.)
            for warning in stats.warning_log:
                record = {
                    "type": "warning",
                    "message": warning,
                }
                f.write(json.dumps(record, ensure_ascii=False) + "\n")

    def convert_batch(
        self,
        input_configs: List[tuple],
        output_dir: Union[str, Path],
        combined: bool = False,
    ) -> Dict[str, TransformStats]:
        """Convert multiple enrichment files.

        Collects DOIs from all input files before building the index once,
        then processes each file using the shared filtered index.

        Args:
            input_configs: List of (input_path, config_path) tuples.
            output_dir: Directory for output files.
            combined: If True, write all enrichments to single file.

        Returns:
            Dictionary mapping input paths to their TransformStats.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        all_stats = {}

        # Pass 1: Collect DOIs from ALL input files and cache configs
        logger.info("Pass 1: Collecting DOIs from all input files...")
        all_dois: Set[str] = set()
        cached_configs: Dict[str, TransformerConfig] = {}

        for input_path, config_path in input_configs:
            input_path = Path(input_path)
            config_path = Path(config_path)

            # Load and cache config
            config = load_config(config_path)
            cached_configs[str(config_path)] = config

            # Extract DOIs from this input file
            dois = extract_dois_from_input(input_path, config)
            logger.info(f"  {input_path.name}: {len(dois):,} DOIs")
            all_dois.update(dois)

        logger.info(f"Total unique DOIs from all files: {len(all_dois):,}")

        # Pass 2: Build filtered index with all collected DOIs
        if not self._index_built:
            logger.info(f"Building filtered index for {len(all_dois):,} DOIs...")
            count = self.records_index.build_index(doi_filter=all_dois)
            logger.info(f"Index built with {count:,} records")
            self._index_built = True

        # Pass 3: Process files using cached configs
        if combined:
            combined_output = output_dir / "enrichments.jsonl"
            logger.info(f"Writing combined output to {combined_output}")

            with open(combined_output, "w", encoding="utf-8") as f:
                for input_path, config_path in input_configs:
                    input_path = Path(input_path)
                    config_path = Path(config_path)

                    config = cached_configs[str(config_path)]
                    transformer_class = get_transformer_class(config)
                    transformer = transformer_class(config, self.records_index)

                    input_format = config.input.format
                    if input_format == "json_array":
                        input_stream = stream_json_array(input_path)
                    else:
                        input_stream = stream_jsonl(input_path)

                    logger.info(f"Processing {input_path}")

                    for enrichment in transformer.process_stream(input_stream):
                        f.write(enrichment.to_json() + "\n")

                    stats = transformer.get_stats()
                    all_stats[str(input_path)] = stats
                    logger.info(f"  {stats.summary()}")
        else:
            for input_path, config_path in input_configs:
                input_path = Path(input_path)
                config_path = Path(config_path)
                output_path = output_dir / f"{input_path.stem}_enrichments.jsonl"

                # Use cached config for processing
                config = cached_configs[str(config_path)]
                stats = self._process_file_with_config(
                    input_path, config, output_path
                )
                all_stats[str(input_path)] = stats

        return all_stats

    def _process_file_with_config(
        self,
        input_path: Path,
        config: TransformerConfig,
        output_path: Path,
        skip_log_path: Optional[Path] = None,
        capture_skipped_input: bool = False,
    ) -> TransformStats:
        """Process a single file with an already-loaded config.

        Internal method used by convert_batch to avoid reloading configs
        and rebuilding the index.

        Args:
            input_path: Path to input enrichment file.
            config: Already-loaded transformer configuration.
            output_path: Path for output JSONL file.
            skip_log_path: Path for skip/warning log JSONL.
            capture_skipped_input: If True, include full input data in skip log.

        Returns:
            TransformStats with conversion statistics.
        """
        if skip_log_path is None:
            skip_log_path = input_path.parent / f"{input_path.stem}_skipped.jsonl"

        transformer_class = get_transformer_class(config)
        transformer = transformer_class(config, self.records_index)

        input_format = config.input.format
        if input_format == "json_array":
            input_stream = stream_json_array(input_path)
        else:
            input_stream = stream_jsonl(input_path)

        logger.info(f"Processing {input_path}")
        logger.info(f"Output: {output_path}")

        count = 0
        validation_errors = 0
        with open(output_path, "w", encoding="utf-8") as f:
            for enrichment in transformer.process_stream(
                input_stream,
                capture_skipped_input=capture_skipped_input
            ):
                enrichment_dict = enrichment.to_dict()
                valid, error = is_valid_enrichment(enrichment_dict)
                if not valid:
                    validation_errors += 1
                    logger.warning(f"Invalid enrichment for DOI {enrichment.doi}: {error}")
                    transformer.stats.record_skip(
                        reason="validation_failed",
                        doi=enrichment.doi,
                        details=error,
                    )
                    continue
                f.write(json.dumps(enrichment_dict, ensure_ascii=False) + "\n")
                count += 1

        if validation_errors > 0:
            logger.warning(f"Skipped {validation_errors} invalid enrichments")

        stats = transformer.get_stats()
        logger.info(f"Conversion complete: {stats.summary()}")
        logger.info(f"Output written to {output_path}")

        if stats.skip_log or stats.warning_log:
            self._write_skip_log(stats, skip_log_path)
            logger.info(f"Skip log written to {skip_log_path}")

        return stats


def stream_enrichments(
    input_path: Union[str, Path],
    config_path: Union[str, Path],
    records_index: RecordsIndex,
) -> Iterator[EnrichmentRecord]:
    """Stream enrichments from an input file.

    Generator function for processing enrichments without writing to disk.

    Args:
        input_path: Path to input enrichment file.
        config_path: Path to YAML configuration file.
        records_index: Pre-built records index.

    Yields:
        EnrichmentRecord instances.
    """
    input_path = Path(input_path)
    config_path = Path(config_path)

    config = load_config(config_path)
    transformer_class = get_transformer_class(config)
    transformer = transformer_class(config, records_index)

    input_format = config.input.format
    if input_format == "json_array":
        input_stream = stream_json_array(input_path)
    else:
        input_stream = stream_jsonl(input_path)

    yield from transformer.process_stream(input_stream)
