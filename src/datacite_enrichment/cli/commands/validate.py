"""Validate commands for the CLI."""

import json
import logging
import sys
from pathlib import Path

import click

from ...config import load_config

logger = logging.getLogger(__name__)


@click.command("validate-config")
@click.argument("config_file", type=click.Path(exists=True, path_type=Path))
def validate_config(config_file: Path):
    """Validate a configuration file.

    CONFIG_FILE: Path to the YAML configuration file to validate
    """
    try:
        config = load_config(config_file)
        click.echo(f"Configuration valid: {config_file}")
        click.echo(f"  Source: {config.enrichment.source}")
        click.echo(f"  Process: {config.enrichment.process}")
        click.echo(f"  Output field: {config.output.field}")
        click.echo(f"  Action: {config.output.action}")

    except FileNotFoundError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"Validation error: {e}", err=True)
        sys.exit(1)


@click.command("inspect-records")
@click.argument("records_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--sample", "-n",
    type=int,
    default=5,
    help="Number of sample records to show"
)
@click.option(
    "--count-only",
    is_flag=True,
    help="Only count records, don't show samples"
)
def inspect_records(records_file: Path, sample: int, count_only: bool):
    """Inspect records.jsonl.gz file structure.

    RECORDS_FILE: Path to the records file to inspect
    """
    import gzip

    click.echo(f"Inspecting {records_file}")

    open_func = gzip.open if records_file.suffix == ".gz" else open
    mode = "rt" if records_file.suffix == ".gz" else "r"

    count = 0
    samples = []

    with open_func(records_file, mode) as f:
        for line in f:
            count += 1
            if not count_only and len(samples) < sample:
                try:
                    record = json.loads(line.strip())
                    samples.append(record)
                except json.JSONDecodeError:
                    pass

            if count % 100000 == 0:
                click.echo(f"  Counted {count:,} records...", nl=False)
                click.echo("\r", nl=False)

    click.echo(f"Total records: {count:,}")

    if not count_only and samples:
        click.echo(f"\nSample record structure:")
        sample_record = samples[0]

        if "attributes" in sample_record:
            attrs = sample_record["attributes"]
            click.echo("  attributes:")
            for key in sorted(attrs.keys())[:20]:
                value = attrs[key]
                if isinstance(value, list):
                    click.echo(f"    {key}: [{len(value)} items]")
                elif isinstance(value, dict):
                    click.echo(f"    {key}: {{...}}")
                else:
                    click.echo(f"    {key}: {type(value).__name__}")

        doi = sample_record.get("id") or sample_record.get("attributes", {}).get("doi")
        if doi:
            click.echo(f"\n  Sample DOI: {doi}")


