"""Streaming export readers with explicit column mappings and bounded inputs."""

import csv
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from groww_pulse.models import Review

FIELDS = set(Review.model_fields) | {"source_id", "author"}


def load_mapping(path: Path | None) -> dict[str, str]:
    if path is None:
        return {name: name for name in FIELDS}
    if path.stat().st_size > 65536:
        raise ValueError("mapping too large")
    payload = yaml.safe_load(path.read_text())
    if not isinstance(payload, dict) or not payload:
        raise ValueError("mapping must be a nonempty canonical-to-source mapping")
    if any(k not in FIELDS or not isinstance(v, str) for k, v in payload.items()):
        raise ValueError("invalid mapping fields")
    return payload


def read_records(path: Path, max_bytes: int, max_record_bytes: int) -> Iterator[Any]:
    if path.stat().st_size > max_bytes:
        raise ValueError("input file exceeds byte limit")
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        with path.open("rb") as stream:
            while line := stream.readline(max_record_bytes + 1):
                if len(line) > max_record_bytes:
                    raise ValueError("record exceeds byte limit")
                try:
                    yield json.loads(line)
                except (ValueError, UnicodeError):
                    yield None
    elif suffix == ".csv":
        # CSV supports quoted newlines. File and field sizes both remain bounded.
        csv.field_size_limit(max_record_bytes)
        with path.open(newline="", encoding="utf-8-sig") as stream:
            reader = csv.DictReader(stream)
            for row in reader:
                if sum(len(str(v).encode()) for v in row.values()) > max_record_bytes:
                    raise ValueError("record exceeds byte limit")
                yield row
    elif suffix == ".json":
        # Arrays require parsing the whole file, bounded independently to 8 MiB.
        if path.stat().st_size > min(max_bytes, 8 * 1024 * 1024):
            raise ValueError("JSON array exceeds 8 MiB; use JSONL")
        payload = json.loads(path.read_text())
        if not isinstance(payload, list):
            raise ValueError("JSON export must be an array")
        for row in payload:
            if len(json.dumps(row).encode()) > max_record_bytes:
                raise ValueError("record exceeds byte limit")
            yield row
    else:
        raise ValueError("supported exports are CSV, JSONL and JSON arrays")
