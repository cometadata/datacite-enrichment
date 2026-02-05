"""Main entry point for the DataCite enrichment CLI."""

import logging
from pathlib import Path
from typing import Optional

import click

from .commands import (
    build_index,
    convert,
    batch,
    merge,
    validate_config,
    inspect_records,
)


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """DataCite Enrichment Converter - Transform enrichment data to DataCite format."""
    pass


cli.add_command(build_index)
cli.add_command(convert)
cli.add_command(batch)
cli.add_command(merge)
cli.add_command(validate_config)
cli.add_command(inspect_records)


def _setup_logging(level: str, log_file: Optional[Path]) -> None:
    """Configure logging for the CLI."""
    handlers = []

    if log_file:
        handlers.append(logging.FileHandler(log_file))
    handlers.append(logging.StreamHandler())

    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=handlers,
    )


if __name__ == "__main__":
    cli()
