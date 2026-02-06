"""Build index command for the CLI."""

import logging
import sys
from pathlib import Path
from typing import Optional

import click

logger = logging.getLogger(__name__)


@click.command("build-index")
@click.argument("input_path", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output", "-o",
    required=True,
    type=click.Path(path_type=Path),
    help="Output SQLite database path"
)
@click.option(
    "--force", "-f",
    is_flag=True,
    default=False,
    help="Overwrite existing database"
)
@click.option(
    "--batch-size", "-b",
    type=int,
    default=10000,
    help="Records per commit batch (default: 10000)"
)
@click.option(
    "--log-level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR"]),
    default="INFO",
    help="Logging level"
)
def build_index(
    input_path: Path,
    output: Path,
    force: bool,
    batch_size: int,
    log_level: str,
):
    """Build SQLite index from DataCite records.

    INPUT_PATH: Path to JSONL file or directory of JSONL files

    Examples:
        datacite-enrich build-index records.jsonl.gz -o records.db
        datacite-enrich build-index /path/to/dois/ -o records.db
        datacite-enrich build-index records.jsonl -o records.db --force
    """
    from ..main import _setup_logging
    from ...core.records.sqlite_index import RecordsSQLiteIndex

    _setup_logging(log_level, None)

    try:
        if output.exists() and not force:
            click.echo(f"Error: Database already exists: {output}", err=True)
            click.echo("Use --force to overwrite", err=True)
            sys.exit(1)

        click.echo(f"Building index from: {input_path}")
        click.echo(f"Output database: {output}")

        index = RecordsSQLiteIndex.build(
            input_path=input_path,
            db_path=output,
            batch_size=batch_size,
            force=force,
        )

        click.echo(f"\nIndex built successfully!")
        click.echo(f"Total records: {index.doi_count:,}")

        index.close()

    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        logger.exception("Error building index")
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
