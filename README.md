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

### Build Index

Before converting or merging, build a SQLite index from your DataCite records for fast lookups:

```bash
datacite-enrich build-index records.jsonl.gz -o records.db
```

From a directory of JSONL files:
```bash
datacite-enrich build-index /path/to/records/ -o records.db
```

**Options:**
- `-o, --output PATH` - Output SQLite database path (required)
- `-f, --force` - Overwrite existing database
- `-b, --batch-size N` - Records per commit batch (default: 10000)

### Convert Enrichments

Convert source data to the standard enrichment format:

```bash
datacite-enrich convert preprint_matches.json configs/preprint_matching.yaml \
  -i records.db \
  -o enrichments.jsonl
```

**Options:**
- `-i, --index PATH` - Path to SQLite index database (required)
- `-o, --output PATH` - Output file (default: `<input>_enrichments.jsonl`)
- `-s, --skip-log PATH` - Log skipped records (default: `<input>_skipped.jsonl`)
- `--capture-input` - Include full input in skip log for debugging

### Merge Enrichments

Merge one or more enrichment files with DataCite records:

```bash
datacite-enrich merge enrichments.jsonl -i records.db -o merged.jsonl
```

Multiple enrichment files:
```bash
datacite-enrich merge preprint.jsonl affiliations.jsonl software.jsonl \
  -i records.db \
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
  -i records.db \
  --mode primary \
  --primary affiliations.jsonl
```

**Options:**
- `-i, --index PATH` - Path to SQLite index database (required)
- `-o, --output PATH` - Output file (default: `merged_records.jsonl`)
- `-m, --mode` - Merge strategy: union, intersection, primary
- `-p, --primary PATH` - Primary file for primary mode
- `--include-unenriched` - Include records with no enrichments
- `-e, --error-log PATH` - Error log file path

### Batch Processing

Process multiple enrichment files with auto-matched configs:

```bash
datacite-enrich batch ./enrichments/ -i records.db -c ./configs/ -o ./output/
```

**Options:**
- `-i, --index PATH` - Path to SQLite index database (required)
- `-o, --output-dir PATH` - Output directory (default: current directory)
- `-c, --config-dir PATH` - Directory containing config files (auto-matches by name)
- `--combined/--separate` - Output to single file or separate files per type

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
  sources:
    - name: "COMET"
      nameType: "Organizational"
      contributorType: "Producer"
  resources:
    - relatedIdentifier: "10.82461/m8a8-m211"
      relatedIdentifierType: "DOI"
      relationType: "IsDocumentedBy"
      resourceTypeGeneral: "Project"

input:
  format: "json_array"
  target_doi_field: "input_doi"

doi_derivation:
  type: "direct"
  source_field: "input_doi"

output:
  field: "relatedIdentifiers"
  action: "insert"

mapping:
  - source_field: "matched_doi"
    target:
      relatedIdentifier: "{value}"
      relatedIdentifierType: "DOI"
      relationType: "IsVersionOf"
    filters:
      - type: "confidence_threshold"
        field: "confidence"
        min_value: 0.85

duplicate_detection:
  enabled: true
  match_fields:
    - "relatedIdentifier"
    - "relationType"
```

See `configs/` for more examples.

## Enrichment Format

Standard enrichment record structure:

```json
{
  "doi": "10.1234/example",
  "contributors": [{
    "name": "COMET",
    "contributorType": "Producer",
    "nameType": "Organizational"
  }],
  "resources": [{
    "relatedIdentifier": "10.82461/m8a8-m211",
    "relatedIdentifierType": "DOI",
    "relationType": "IsDocumentedBy",
    "resourceTypeGeneral": "Project"
  }],
  "action": "insert",
  "field": "relatedIdentifiers",
  "enrichedValue": {
    "relatedIdentifier": "10.5678/preprint",
    "relatedIdentifierType": "DOI",
    "relationType": "IsVersionOf"
  }
}
```

## Pipeline Example

```bash
# 1. Build index from DataCite records
datacite-enrich build-index records.jsonl.gz -o records.db

# 2. Convert preprint matches
datacite-enrich convert preprints.json configs/preprint_matching.yaml \
  -i records.db -o preprints_enriched.jsonl

# 3. Convert author affiliations
datacite-enrich convert affiliations.json configs/author_affiliations.yaml \
  -i records.db -o affiliations_enriched.jsonl

# 4. Merge all enrichments
datacite-enrich merge preprints_enriched.jsonl affiliations_enriched.jsonl \
  -i records.db \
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
