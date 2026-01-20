import json
import tempfile
from pathlib import Path

from datacite_enrichment.core.records.streaming import (
    stream_jsonl,
    stream_json_array,
    count_jsonl,
    count_json_array,
)


def test_stream_jsonl():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"id": 1}\n')
        f.write('{"id": 2}\n')
        path = Path(f.name)

    try:
        records = list(stream_jsonl(path))
        assert len(records) == 2
        assert records[0]["id"] == 1
        assert records[1]["id"] == 2
    finally:
        path.unlink()


def test_stream_jsonl_skips_empty_lines():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"id": 1}\n')
        f.write('\n')
        f.write('{"id": 2}\n')
        path = Path(f.name)

    try:
        records = list(stream_jsonl(path))
        assert len(records) == 2
    finally:
        path.unlink()


def test_count_jsonl():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
        f.write('{"id": 1}\n')
        f.write('{"id": 2}\n')
        f.write('{"id": 3}\n')
        path = Path(f.name)

    try:
        assert count_jsonl(path) == 3
    finally:
        path.unlink()


def test_stream_json_array():
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump([{"id": 1}, {"id": 2}], f)
        path = Path(f.name)

    try:
        records = list(stream_json_array(path))
        assert len(records) == 2
    finally:
        path.unlink()
