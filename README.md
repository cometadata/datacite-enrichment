# datacite-enrichment

Convert and merge enrichment data into DataCite metadata records.

## Overview

This tool takes enrichment data from various sources (preprint matching, author affiliations, software URLs, etc.) and merges it into DataCite metadata records. It handles:

- Converting source-specific formats to a standard enrichment schema
- Matching enrichments to records by DOI
- Merging multiple enrichment sources with configurable strategies
- Tracking provenance metadata for all enrichments

## Installation

```bash
pip install -e .
```

Or with uv:
```bash
uv pip install -e .
```

## Usage

### Convert Enrichments

Convert source data to the standard enrichment format:

```bash
datacite-enrich convert preprint_matches.json configs/preprint_matching.yaml \
  -r records.jsonl.gz \
  -o enrichments.jsonl
```

**Options:**
- `-r, --records PATH` - Path to records.jsonl.gz (required)
- `-o, --output PATH` - Output file (default: `<input>_enrichments.jsonl`)
- `-s, --skip-log PATH` - Log skipped records (default: `<input>_skipped.jsonl`)
- `--capture-input` - Include full input in skip log for debugging

### Merge Enrichments

Merge one or more enrichment files with DataCite records:

```bash
datacite-enrich merge enrichments.jsonl -r records.jsonl.gz -o merged.jsonl
```

Multiple enrichment files:
```bash
datacite-enrich merge preprint.jsonl affiliations.jsonl software.jsonl \
  -r records.jsonl.gz \
  -o merged.jsonl \
  --mode union
```

**Merge Modes:**
- `union` (default) - Include DOIs from ANY enrichment file
- `intersection` - Only DOIs that appear in ALL files
- `primary` - DOIs from primary file, with enrichments from others where they overlap

```bash
# Primary mode example
datacite-enrich merge affiliations.jsonl preprints.jsonl \
  -r records.jsonl.gz \
  --mode primary \
  --primary affiliations.jsonl
```

**Options:**
- `-r, --records PATH` - Path to records.jsonl.gz (required)
- `-o, --output PATH` - Output file (default: `merged_records.jsonl`)
- `-m, --mode` - Merge strategy: union, intersection, primary
- `-p, --primary PATH` - Primary file for primary mode
- `--include-unenriched` - Include records with no enrichments

### Batch Processing

Process multiple enrichment files with their configs:

```bash
datacite-enrich batch configs/ -r records.jsonl.gz -o output/
```

### Utility Commands

```bash
# Validate a configuration file
datacite-enrich validate-config configs/preprint_matching.yaml

# Inspect records file structure
datacite-enrich inspect-records records.jsonl.gz --sample 5
```

## Configuration

Enrichment configurations are YAML files that define how to transform source data:

```yaml
# configs/preprint_matching.yaml
enrichment:
  source: "Preprint Matching Service"
  process: "DOI-to-DOI matching"

input:
  doi_field: "dataset_doi"
  value_field: "preprint_doi"

output:
  field: "relatedIdentifiers"
  action: "insert_child"
  template:
    relatedIdentifier: "{{ value }}"
    relatedIdentifierType: "DOI"
    relationType: "IsVersionOf"
```

See `configs/` for example configurations.

## Enrichment Format

Standard enrichment record structure:

```json
{
  "doi": "10.1234/example",
  "action": "insert_child",
  "field": "relatedIdentifiers",
  "originalValue": null,
  "enrichedValue": {
    "relatedIdentifier": "10.5678/preprint",
    "relatedIdentifierType": "DOI",
    "relationType": "IsVersionOf"
  },
  "sources": [{
    "name": "Preprint Matching Service",
    "contributorType": "Producer"
  }],
  "created": "2024-01-01T00:00:00Z",
  "updated": "2024-01-01T00:00:00Z"
}
```

## Pipeline Example

```bash
# 1. Extract software URLs (using extract-software-repos)
extract-software-repos extract-software records.jsonl.gz -o software.jsonl

# 2. Convert preprint matches
datacite-enrich convert preprints.json configs/preprint_matching.yaml \
  -r records.jsonl.gz -o preprints_enriched.jsonl

# 3. Convert author affiliations
datacite-enrich convert affiliations.json configs/author_affiliations.yaml \
  -r records.jsonl.gz -o affiliations_enriched.jsonl

# 4. Merge all enrichments
datacite-enrich merge software.jsonl preprints_enriched.jsonl affiliations_enriched.jsonl \
  -r records.jsonl.gz \
  -o final_merged.jsonl \
  --mode union
```

## Development

```bash
# Install with dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest tests/ -v

# Run linter
ruff check .
```
