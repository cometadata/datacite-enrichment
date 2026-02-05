"""Convert commands for the CLI."""

import logging
import sys
from pathlib import Path
from typing import List, Optional, Tuple

import click

from ...converter import Converter
from ...core.records.sqlite_index import RecordsSQLiteIndex

logger = logging.getLogger(__name__)


def _match_inputs_with_configs(
    input_dir: Path,
    config_dir: Optional[Path]
) -> List[Tuple[Path, Path]]:
    """Match input files with their configuration files.

    Args:
        input_dir: Directory containing input files.
        config_dir: Directory containing config files.

    Returns:
        List of (input_path, config_path) tuples.
    """
    results = []

    input_files = list(input_dir.glob("*.json"))

    if not config_dir:
        config_dir = input_dir

    for input_file in input_files:
        stem = input_file.stem

        config_candidates = [
            config_dir / f"{stem}.yaml",
            config_dir / f"{stem}.yml",
            config_dir / f"{stem}_config.yaml",
            config_dir / f"{stem}_config.yml",
        ]

        for part in stem.split("_"):
            config_candidates.append(config_dir / f"{part}.yaml")
            config_candidates.append(config_dir / f"{part}.yml")

        for config_path in config_candidates:
            if config_path.exists():
                results.append((input_file, config_path))
                break

    return results


@click.command()
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.argument("config_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--index", "-i",
    required=True,
    type=click.Path(exists=True, path_type=Path),
    help="Path to SQLite index database (created with build-index)"
)
@click.option(
    "--output", "-o",
    type=click.Path(path_type=Path),
    help="Output file path (default: <input>_enrichments.jsonl)"
)
@click.option(
    "--skip-log", "-s",
    type=click.Path(path_type=Path),
    help="Skip/warning log file path (default: <input>_skipped.jsonl)"
)
@click.option(
    "--capture-input/--no-capture-input",
    default=False,
    help="Include full input data in skip log for debugging"
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"]),
    default="INFO",
    help="Logging level"
)
@click.option(
    "--log-file",
    type=click.Path(path_type=Path),
    help="Log file path (default: stderr)"
)
@click.pass_context
def convert(
    ctx,
    input_file: Path,
    config_file: Path,
    index: Path,
    output: Optional[Path],
    skip_log: Optional[Path],
    capture_input: bool,
    log_level: str,
    log_file: Optional[Path],
):
    """Convert a single enrichment file to DataCite format.

    INPUT_FILE: Path to the enrichment source file (JSON or JSONL)
    CONFIG_FILE: Path to the YAML configuration file

    Example:
        datacite-enrich convert preprint_matches.json configs/preprint.yaml -i records.db
    """
    from ..main import _setup_logging
    _setup_logging(log_level, log_file)

    try:
        records_index = RecordsSQLiteIndex(index)
        converter = Converter(records_index, log_level)
        stats = converter.convert_file(
            input_file,
            config_file,
            output,
            skip_log_path=skip_log,
            capture_skipped_input=capture_input,
        )

        click.echo(f"\nConversion complete: {stats.summary()}")
        click.echo(f"Enrichments created: {stats.enrichments_created:,}")

        if stats.skip_log:
            click.echo(f"Skipped records: {len(stats.skip_log):,}")
        if stats.warning_log:
            click.echo(f"Warnings (unmatched names, etc.): {len(stats.warning_log):,}")

    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"Configuration error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        logger.exception("Unexpected error during conversion")
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)


@click.command()
@click.argument("input_dir", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--index", "-i",
    required=True,
    type=click.Path(exists=True, path_type=Path),
    help="Path to SQLite index database (created with build-index)"
)
@click.option(
    "--output-dir", "-o",
    type=click.Path(path_type=Path),
    default=".",
    help="Output directory (default: current directory)"
)
@click.option(
    "--config-dir", "-c",
    type=click.Path(exists=True, path_type=Path),
    help="Directory containing config files (auto-matches by name)"
)
@click.option(
    "--combined/--separate",
    default=False,
    help="Output all enrichments to single file (--combined) or separate per type (--separate)"
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"]),
    default="INFO",
    help="Logging level"
)
@click.pass_context
def batch(
    ctx,
    input_dir: Path,
    index: Path,
    output_dir: Path,
    config_dir: Optional[Path],
    combined: bool,
    log_level: str,
):
    """Process multiple enrichment files in batch.

    INPUT_DIR: Directory containing enrichment source files

    Example:
        datacite-enrich batch ./enrichments/ -i records.db -c ./configs/ -o ./output/
    """
    from ..main import _setup_logging
    _setup_logging(log_level, None)

    # Find input files and match with configs
    input_configs = _match_inputs_with_configs(input_dir, config_dir)

    if not input_configs:
        click.echo("No input files found or no matching configs", err=True)
        sys.exit(1)

    click.echo(f"Found {len(input_configs)} input file(s) to process")

    try:
        records_index = RecordsSQLiteIndex(index)
        converter = Converter(records_index, log_level)
        all_stats = converter.convert_batch(input_configs, output_dir, combined)

        click.echo("\nBatch conversion complete:")
        total_enrichments = 0
        for input_path, stats in all_stats.items():
            click.echo(f"  {Path(input_path).name}: {stats.enrichments_created:,} enrichments")
            total_enrichments += stats.enrichments_created

        click.echo(f"\nTotal enrichments: {total_enrichments:,}")

    except Exception as e:
        logger.exception("Unexpected error during batch conversion")
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
