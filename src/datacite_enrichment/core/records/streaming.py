"""Streaming utilities for processing large JSON files."""

import gzip
import json
from pathlib import Path
from typing import Any, Dict, Iterator, Union

import ijson


def stream_json_array(file_path: Union[str, Path]) -> Iterator[Dict[str, Any]]:
    """Stream items from a JSON array using ijson for memory efficiency."""
    file_path = Path(file_path)

    with open(file_path, "rb") as f:
        parser = ijson.items(f, "item")
        for item in parser:
            yield item


def stream_jsonl(file_path: Union[str, Path]) -> Iterator[Dict[str, Any]]:
    file_path = Path(file_path)

    open_func = gzip.open if file_path.suffix == ".gz" else open
    mode = "rt" if file_path.suffix == ".gz" else "r"

    with open_func(file_path, mode) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def stream_gzipped_jsonl(file_path: Union[str, Path]) -> Iterator[Dict[str, Any]]:
    file_path = Path(file_path)

    with gzip.open(file_path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def count_json_array(file_path: Union[str, Path]) -> int:
    count = 0
    for _ in stream_json_array(file_path):
        count += 1
    return count


def count_jsonl(file_path: Union[str, Path]) -> int:
    count = 0
    for _ in stream_jsonl(file_path):
        count += 1
    return count
