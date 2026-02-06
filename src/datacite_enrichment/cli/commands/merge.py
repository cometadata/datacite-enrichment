"""Merge command for the CLI."""

import logging
import sys
from pathlib import Path
from typing import Optional, Tuple

import click

from ...merging import Merger
from ...core.records.sqlite_index import RecordsSQLiteIndex

logger = logging.getLogger(__name__)


@click.command()
@click.argument(
    "enrichment_files",
    nargs=-1,
    type=click.Path(exists=True, path_type=Path),
    required=True
)
@click.option(
    "--index", "-i",
    required=True,
    type=click.Path(exists=True, path_type=Path),
    help="Path to SQLite index database (created with build-index)"
)
@click.option(
    "--output", "-o",
    type=click.Path(path_type=Path),
    default="merged_records.jsonl",
    help="Output file path (default: merged_records.jsonl)"
)
@click.option(
    "--mode", "-m",
    type=click.Choice(["union", "intersection", "primary"]),
    default="union",
    help="Merge mode: union (DOIs in any file), intersection (DOIs in all files), or primary (DOIs in primary file)"
)
@click.option(
    "--primary", "-p",
    type=click.Path(exists=True, path_type=Path),
    help="Primary enrichment file (required for --mode=primary). DOIs from this file are processed, with enrichments from other files applied where they overlap."
)
@click.option(
    "--include-unenriched/--no-include-unenriched",
    default=False,
    help="Include records that have no enrichments"
)
@click.option(
    "--error-log", "-e",
    type=click.Path(path_type=Path),
    help="Error log file path"
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"]),
    default="INFO",
    help="Logging level"
)
@click.pass_context
def merge(
    ctx,
    enrichment_files: Tuple[Path, ...],
    index: Path,
    output: Path,
    mode: str,
    primary: Optional[Path],
    include_unenriched: bool,
    error_log: Optional[Path],
    log_level: str,
):
    """Merge enrichment files with DataCite records.

    ENRICHMENT_FILES: One or more enrichment JSONL files

    The merge command applies enrichments to the original records and outputs
    merged records with an 'enrichments' field containing provenance metadata.

    Modes:
      - union: Merge DOIs that appear in ANY enrichment file (default)
      - intersection: Only merge DOIs that appear in ALL enrichment files
      - primary: Merge DOIs from primary file, with enrichments from other files where they overlap

    Example:
        datacite-enrich merge preprint_enrichments.jsonl author_affiliations.jsonl \\
            -i records.db -o merged.jsonl --mode union

        datacite-enrich merge affiliation.jsonl preprint.jsonl \\
            -i records.db --mode primary --primary affiliation.jsonl
    """
    from ..main import _setup_logging
    _setup_logging(log_level, None)

    if not enrichment_files:
        click.echo("Error: At least one enrichment file is required", err=True)
        sys.exit(1)

    if mode == "primary" and primary is None:
        click.echo("Error: --primary option is required when using --mode=primary", err=True)
        sys.exit(1)

    try:
        records_index = RecordsSQLiteIndex(index)
        merger = Merger(
            records_index=records_index,
            enrichment_paths=list(enrichment_files),
            mode=mode,
            primary_path=primary,
            log_level=log_level
        )

        click.echo(f"Building enrichment index from {len(enrichment_files)} file(s)...")
        merger.build_enrichment_index()

        click.echo(f"Merging in {mode} mode...")
        stats = merger.merge(
            output_path=output,
            include_unenriched=include_unenriched
        )

        click.echo("\nMerge complete!")
        click.echo(f"Output: {output}")
        click.echo(f"\n{stats.summary()}")

        if error_log and stats.errors > 0:
            merger.write_error_log(error_log)
            click.echo(f"\nError log: {error_log}")

    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"Configuration error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        logger.exception("Unexpected error during merge")
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
