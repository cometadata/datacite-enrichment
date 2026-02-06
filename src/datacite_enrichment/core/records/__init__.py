"""Record streaming and indexing utilities."""
from .streaming import (
    stream_json_array,
    stream_jsonl,
    stream_gzipped_jsonl,
    count_json_array,
    count_jsonl,
)
from .indexing import (
    MinimalRecord,
    ParsedEnrichment,
    EnrichmentIndex,
)
from .sqlite_index import RecordsSQLiteIndex

__all__ = [
    "stream_json_array",
    "stream_jsonl",
    "stream_gzipped_jsonl",
    "count_json_array",
    "count_jsonl",
    "MinimalRecord",
    "ParsedEnrichment",
    "EnrichmentIndex",
    "RecordsSQLiteIndex",
]
