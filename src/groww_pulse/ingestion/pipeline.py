"""Atomic imports with immutable run evidence and metadata-only rejected records."""

import hashlib
import json
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from groww_pulse.config import Settings
from groww_pulse.ingestion.exports import load_mapping, read_records
from groww_pulse.ingestion.normalization import (
    QUALITY_VERSION,
    RecordIssue,
    normalize,
    reporting_window,
)
from groww_pulse.ingestion.privacy import POLICY_VERSION
from groww_pulse.models import SourceManifest
from groww_pulse.storage import Store


def file_hash(path: Path, max_bytes: int) -> str:
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            count += len(chunk)
            if count > max_bytes:
                raise ValueError("input exceeds byte limit")
            digest.update(chunk)
    return digest.hexdigest()


def source_manifest(path: Path, snapshot_id: str | None) -> dict[str, Any]:
    manifest = path.parent / "manifest.json"
    if not manifest.exists():
        return {"provenance": "export_without_manifest", "coverage_complete": False}
    if manifest.stat().st_size > 65536:
        raise ValueError("manifest exceeds limit")
    payload = json.loads(manifest.read_text())
    if not isinstance(payload, dict) or not isinstance(payload.get("sources"), dict):
        raise ValueError("invalid manifest shape")
    # Preserve only known operational fields, never arbitrary source payloads.
    sources: dict[str, dict[str, Any]] = {}
    for name, info in payload.get("sources", {}).items():
        if name not in {"google_play", "app_store"} or not isinstance(info, dict):
            raise ValueError("invalid manifest source")
        safe: dict[str, Any] = {}
        for field in (
            "saved_reviews",
            "records_observed",
            "redacted_reviews",
            "requests",
        ):
            value = info.get(field)
            if value is not None:
                if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                    raise ValueError("invalid manifest count")
                safe[field] = value
        if info.get("stop_reason") in {
            "historical_boundary_reached",
            "feed_page_limit",
            "empty_page",
            "no_continuation",
            "source_error",
            "request_limit",
            "runtime_limit",
        }:
            safe["stop_reason"] = info["stop_reason"]
        errors = info.get("errors", [])
        if not isinstance(errors, list):
            raise ValueError("invalid manifest errors")
        safe["source_error_count"] = len(errors)
        pages = info.get("pages_fetched", [])
        if not isinstance(pages, list) or any(
            type(page) is not int or not 1 <= page <= 10 for page in pages
        ):
            raise ValueError("invalid manifest feed pages")
        if pages:
            safe["pages_fetched"] = pages
        safe["coverage_complete"] = False
        safe["date_semantics"] = (
            "updated_timestamp" if name == "app_store" else "source_epoch_timestamp"
        )
        sources[name] = safe
    typed = SourceManifest.model_validate_json(
        json.dumps(
            {
                "snapshot_id": payload["snapshot_id"],
                "retrieved_at": payload["retrieved_at"],
                "sources": sources,
                "coverage_complete": False,
            }
        )
    )
    if snapshot_id is not None and typed.snapshot_id != snapshot_id:
        raise ValueError("configured snapshot does not match manifest")
    if typed.retrieved_at > datetime.now(UTC):
        raise ValueError("future retrieval timestamp")
    return typed.model_dump(mode="json")


def import_reviews(
    store: Store, settings: Settings, execution_id: str
) -> dict[str, Any]:
    started = time.monotonic()
    if not settings.input_paths:
        raise ValueError("configure at least one input")
    assert settings.week_start is not None
    history, start, end = reporting_window(
        settings.week_start, settings.timezone, settings.historical_weeks
    )
    mapping = load_mapping(settings.source_mapping)
    key = None
    if settings.reference_key.exists():
        if settings.reference_key.stat().st_size != 32:
            raise ValueError("invalid reference key")
        key = settings.reference_key.read_bytes()
    inputs = []
    total_bytes = 0
    for index, path in enumerate(settings.input_paths):
        total_bytes += path.stat().st_size
        if total_bytes > settings.max_input_bytes:
            raise ValueError("combined input exceeds byte limit")
        inputs.append(
            {
                "input_index": index,
                "sha256": file_hash(path, settings.max_input_bytes),
                "manifest": source_manifest(path, settings.snapshot_id),
            }
        )
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "inputs": inputs,
                "mapping": mapping,
                "timezone": settings.timezone,
                "history": history.isoformat(),
                "start": start.isoformat(),
                "end": end.isoformat(),
                "scope": settings.source_scope,
                "privacy": POLICY_VERSION,
                "quality": QUALITY_VERSION,
                "key_hash": hashlib.sha256(key).hexdigest() if key else None,
                "limits": [settings.max_records, settings.max_record_bytes],
                "formats": [p.suffix.lower() for p in settings.input_paths],
            },
            sort_keys=True,
        ).encode()
    ).hexdigest()
    if time.monotonic() - started > settings.max_seconds:
        raise ValueError("import time limit reached")
    connection = store.connection
    connection.execute("BEGIN IMMEDIATE")
    try:
        cached = connection.execute(
            "SELECT execution_id,summary FROM imports WHERE fingerprint=? "
            "ORDER BY rowid DESC LIMIT 1",
            (fingerprint,),
        ).fetchone()
        if cached:
            summary: dict[str, Any] = json.loads(cached["summary"])
            connection.execute(
                "INSERT INTO run_reviews SELECT "
                "?,store,review_ref,content_hash,payload,flags,"
                "current_week FROM run_reviews WHERE execution_id=?",
                (execution_id, cached["execution_id"]),
            )
            connection.execute(
                "INSERT INTO import_decisions SELECT "
                "?,input_index,row_number,category,reason "
                "FROM import_decisions WHERE execution_id=?",
                (execution_id, cached["execution_id"]),
            )
            changes = connection.execute(
                "SELECT SUM(r.review_ref IS NULL), "
                "SUM(r.review_ref IS NOT NULL AND r.payload != rr.payload), "
                "SUM(r.payload = rr.payload) FROM run_reviews rr LEFT JOIN reviews r "
                "ON r.store=rr.store AND r.review_ref=rr.review_ref WHERE "
                "rr.execution_id=?",
                (execution_id,),
            ).fetchone()
            cache_counts = dict(
                zip(
                    ("new", "changed", "unchanged"),
                    (int(value or 0) for value in changes),
                    strict=True,
                )
            )
            connection.execute(
                "INSERT INTO reviews SELECT store,review_ref,payload FROM run_reviews "
                "WHERE execution_id=? ON CONFLICT(store,review_ref) DO UPDATE "
                "SET payload=excluded.payload WHERE reviews.payload != "
                "excluded.payload",
                (execution_id,),
            )
            summary.update(
                {
                    "cached_from": cached["execution_id"],
                    **cache_counts,
                    "duration_seconds": time.monotonic() - started,
                }
            )
            connection.execute(
                "INSERT INTO imports VALUES (?,?,?)",
                (execution_id, fingerprint, json.dumps(summary)),
            )
            if time.monotonic() - started > settings.max_seconds:
                raise ValueError("import time limit reached")
            connection.commit()
            return summary
        counts: Counter[str] = Counter()
        reasons: Counter[str] = Counter()
        per_store: dict[str, dict[str, Any]] = {
            name: {
                "usable": 0,
                "current_week": 0,
                "date_min": None,
                "date_max": None,
                "coverage_complete": False,
            }
            for name in settings.source_scope
        }
        for input_index, path in enumerate(settings.input_paths):
            for row_number, raw in enumerate(
                read_records(path, settings.max_input_bytes, settings.max_record_bytes),
                1,
            ):
                counts["loaded"] += 1
                if (
                    counts["loaded"] > settings.max_records
                    or time.monotonic() - started > settings.max_seconds
                ):
                    raise ValueError("import resource limit reached")
                try:
                    review, flags = normalize(
                        raw,
                        mapping,
                        settings.timezone,
                        key,
                        csv_input=path.suffix.lower() == ".csv",
                    )
                    if review.store not in settings.source_scope:
                        raise RecordIssue("excluded", "outside_source_scope")
                    if review.date < history or review.date >= end:
                        raise RecordIssue("excluded", "outside_reporting_context")
                except RecordIssue as issue:
                    counts[issue.category] += 1
                    reasons[issue.reason] += 1
                    connection.execute(
                        "INSERT INTO import_decisions VALUES (?,?,?,?,?)",
                        (
                            execution_id,
                            input_index,
                            row_number,
                            issue.category,
                            issue.reason,
                        ),
                    )
                    continue
                payload = review.model_dump_json()
                content_hash = hashlib.sha256(payload.encode()).hexdigest()
                previous = connection.execute(
                    "SELECT content_hash FROM run_reviews WHERE "
                    "execution_id=? AND store=? AND review_ref=?",
                    (execution_id, review.store, review.review_ref),
                ).fetchone()
                if previous:
                    if previous[0] != content_hash:
                        # Posting dates cannot reliably order conflicting edits.
                        raise ValueError(
                            "conflicting records share one source identity"
                        )
                    counts["duplicate"] += 1
                    reasons["duplicate_identity"] += 1
                    connection.execute(
                        "INSERT INTO import_decisions VALUES (?,?,?,?,?)",
                        (
                            execution_id,
                            input_index,
                            row_number,
                            "duplicate",
                            "duplicate_identity",
                        ),
                    )
                    continue
                current = review.date >= start
                counts["usable"] += 1
                counts["current_week"] += int(current)
                counts["redacted"] += int(review.redacted)
                for flag, enabled in flags.items():
                    counts[flag] += int(enabled)
                stats = per_store.setdefault(
                    review.store,
                    {
                        "usable": 0,
                        "current_week": 0,
                        "date_min": review.date.isoformat(),
                        "date_max": review.date.isoformat(),
                        "coverage_complete": False,
                    },
                )
                stats["usable"] += 1
                stats["current_week"] += int(current)
                stats["date_min"] = min(
                    stats["date_min"] or review.date.isoformat(),
                    review.date.isoformat(),
                )
                stats["date_max"] = max(
                    stats["date_max"] or review.date.isoformat(),
                    review.date.isoformat(),
                )
                old = connection.execute(
                    "SELECT payload FROM reviews WHERE store=? AND review_ref=?",
                    (review.store, review.review_ref),
                ).fetchone()
                outcome = (
                    "new"
                    if old is None
                    else ("unchanged" if old[0] == payload else "changed")
                )
                counts[outcome] += 1
                if outcome != "unchanged":
                    connection.execute(
                        "INSERT INTO reviews VALUES (?,?,?) ON "
                        "CONFLICT(store,review_ref) "
                        "DO UPDATE SET payload=excluded.payload",
                        (review.store, review.review_ref, payload),
                    )
                connection.execute(
                    "INSERT INTO run_reviews VALUES (?,?,?,?,?,?,?)",
                    (
                        execution_id,
                        review.store,
                        review.review_ref,
                        content_hash,
                        payload,
                        json.dumps(flags),
                        int(current),
                    ),
                )
        # Detect a source file changed during parsing. No partial import is committed.
        for index, path in enumerate(settings.input_paths):
            if file_hash(path, settings.max_input_bytes) != inputs[index]["sha256"]:
                raise ValueError("input changed during import")
        summary = {
            name: counts[name]
            for name in (
                "loaded",
                "invalid",
                "excluded",
                "uncertain",
                "duplicate",
                "usable",
                "current_week",
                "new",
                "changed",
                "unchanged",
                "redacted",
                "generic_feedback",
                "assumed_timezone",
                "fallback_reference",
            )
        }
        summary.update(
            {
                "status": "INPUT_READY" if counts["current_week"] else "NO_DATA",
                "reasons": dict(reasons),
                "stores": per_store,
                "inputs": inputs,
                "history_start": history.isoformat(),
                "week_start": start.isoformat(),
                "end_exclusive": end.isoformat(),
                "privacy_policy": POLICY_VERSION,
                "quality_policy": QUALITY_VERSION,
                "coverage_complete": False,
                "duration_seconds": time.monotonic() - started,
                "cached_from": None,
            }
        )
        connection.execute(
            "INSERT INTO imports VALUES (?,?,?)",
            (execution_id, fingerprint, json.dumps(summary)),
        )
        if time.monotonic() - started > settings.max_seconds:
            raise ValueError("import time limit reached")
        connection.commit()
        return summary
    except Exception:
        connection.rollback()
        raise
