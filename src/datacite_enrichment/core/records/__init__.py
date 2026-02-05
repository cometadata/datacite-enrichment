"""Record streaming and indexing utilities."""
from .streaming import (
    stream_json_array,
    stream_jsonl,
    stream_gzipped_jsonl,
    count_json_array,
    count_jsonl,
    extract_dois_from_input,
)
from .indexing import (
    MinimalRecord,
    RecordsIndex,
    ParsedEnrichment,
    EnrichmentIndex,
)

__all__ = [
    "stream_json_array",
    "stream_jsonl",
    "stream_gzipped_jsonl",
    "count_json_array",
    "count_jsonl",
    "extract_dois_from_input",
    "MinimalRecord",
    "RecordsIndex",
    "ParsedEnrichment",
    "EnrichmentIndex",
]
